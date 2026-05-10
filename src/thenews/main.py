from __future__ import annotations

import argparse
import logging
import os
import sys
from collections import defaultdict
from datetime import date as date_cls
from pathlib import Path

from .ai.bedrock import BedrockClient, CredentialsError
from .config import Config, load_config
from .models import Article, Digest, TopicDigest
from .ranking import cluster_articles, rank_topic
from .render.render import render_digest, render_digest_json, render_index, render_index_json
from .sources.google_news import fetch_topic
from .storage.files import Storage

logger = logging.getLogger(__name__)


def _load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def run(
    *,
    project_root: Path,
    config_path: Path,
    dry_run: bool = False,
    today: str | None = None,
) -> Path:
    _load_dotenv(project_root / ".env")
    config = load_config(config_path)

    storage = Storage(project_root / "data")
    seen = storage.load_seen()
    today = today or date_cls.today().isoformat()

    bedrock: BedrockClient | None = None
    if not dry_run:
        bedrock = BedrockClient(storage=storage)

    topic_digests: list[TopicDigest] = []
    total = 0

    by_topic: dict[str, list[Article]] = defaultdict(list)

    for topic in config.topics:
        logger.info("Buscando: %s", topic.name)
        articles = fetch_topic(topic, config.defaults.lookback_hours)
        logger.info("  %d artigos brutos", len(articles))

        fresh = [a for a in articles if not storage.is_seen(seen, a.hash)]
        logger.info("  %d novos após dedup", len(fresh))

        clustered = cluster_articles(fresh)
        logger.info("  %d após clustering", len(clustered))

        by_topic[topic.name] = clustered

    if dry_run:
        for topic in config.topics:
            articles = by_topic.get(topic.name, [])
            print(f"\n=== {topic.name} ({len(articles)} novos) ===")
            for a in articles[:10]:
                print(f"  [{a.language}] {a.title}  ({a.source})")
                if a.cluster_size > 1:
                    print(f"      +{a.cluster_size - 1} fonte(s) similar(es)")
        return Path()

    assert bedrock is not None
    for topic in config.topics:
        articles = by_topic.get(topic.name, [])
        for a in articles:
            try:
                result = bedrock.summarize_and_score(a)
                a.ai_summary = result.get("summary") or []
                a.relevance = float(result.get("relevance") or 0)
            except Exception as e:
                logger.exception("Falha no Bedrock para %s", a.hash)
                a.error = str(e)
                a.relevance = 0.0

        ranked = rank_topic(articles, topic.max_articles)
        for a in ranked:
            storage.mark_seen(seen, a.hash, url=a.url, title=a.title, topic=a.topic)
        total += len(ranked)
        topic_digests.append(TopicDigest(topic=topic.name, articles=ranked))

    storage.save_seen(seen, ttl_days=config.defaults.dedup_ttl_days)

    digest = Digest(date=today, topics=topic_digests, total_articles=total)
    digest_path = render_digest(digest, storage.digests_dir)
    render_digest_json(digest, storage.digests_dir)
    render_index(storage.digests_dir)
    render_index_json(storage.digests_dir)
    logger.info("Digest gerado: %s", digest_path)
    return digest_path


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="thenews", description="Bot diário de notícias por tema.")
    parser.add_argument("--config", default=None, help="Caminho do topics.yaml (default: config/topics.yaml)")
    parser.add_argument("--dry-run", action="store_true", help="Busca e lista sem chamar o Bedrock")
    parser.add_argument("--date", default=None, help="Sobrescreve a data (YYYY-MM-DD), útil para testes")
    parser.add_argument("--verbose", "-v", action="store_true", help="Log em DEBUG")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    project_root = _find_project_root(Path.cwd())
    config_path = Path(args.config) if args.config else project_root / "config" / "topics.yaml"
    if not config_path.exists():
        print(f"Config não encontrado em {config_path}", file=sys.stderr)
        return 2

    try:
        run(
            project_root=project_root,
            config_path=config_path,
            dry_run=args.dry_run,
            today=args.date,
        )
    except CredentialsError as e:
        logger.error("%s", e)
        print(f"\nErro de credenciais AWS:\n  {e}\n", file=sys.stderr)
        return 3
    except Exception as e:
        logger.exception("Erro fatal: %s", e)
        return 1
    return 0


def _find_project_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "pyproject.toml").exists() or (candidate / "config" / "topics.yaml").exists():
            return candidate
    return start
