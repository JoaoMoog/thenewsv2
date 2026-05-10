from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..models import Article, Digest

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).parent / "templates"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _score_class(relevance: float) -> str:
    if relevance >= 7:
        return "high"
    if relevance >= 4:
        return "mid"
    return "low"


def _build_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "j2"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals["score_class"] = _score_class
    return env


def _read_css() -> str:
    return (TEMPLATES_DIR / "style.css").read_text(encoding="utf-8")


def render_digest(digest: Digest, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    env = _build_env()
    template = env.get_template("digest.html.j2")

    existing = sorted(_existing_dates(output_dir))
    prev_date = None
    next_date = None
    if digest.date in existing:
        idx = existing.index(digest.date)
        if idx > 0:
            prev_date = existing[idx - 1]
        if idx < len(existing) - 1:
            next_date = existing[idx + 1]
    else:
        earlier = [d for d in existing if d < digest.date]
        if earlier:
            prev_date = earlier[-1]

    html = template.render(
        digest=digest,
        prev_date=prev_date,
        next_date=next_date,
        css=_read_css(),
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )

    path = output_dir / f"{digest.date}.html"
    path.write_text(html, encoding="utf-8")
    return path


def render_index(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    env = _build_env()
    template = env.get_template("index.html.j2")

    entries = []
    for date in sorted(_existing_dates(output_dir), reverse=True):
        file = output_dir / f"{date}.html"
        # contagem aproximada: número de cards no HTML (sem parser pesado)
        try:
            text = file.read_text(encoding="utf-8")
            count = text.count('<article class="card">')
        except OSError:
            count = 0
        entries.append({"date": date, "count": count})

    html = template.render(
        entries=entries,
        css=_read_css(),
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )
    path = output_dir / "index.html"
    path.write_text(html, encoding="utf-8")
    return path


def _existing_dates(output_dir: Path) -> list[str]:
    return [
        f.stem
        for f in output_dir.glob("*.html")
        if f.stem != "index" and DATE_RE.match(f.stem)
    ]


def _article_to_dict(article: Article) -> dict:
    data = asdict(article)
    pub = article.published_at
    data["published_at"] = pub.isoformat() if pub is not None else None
    return data


def render_digest_json(digest: Digest, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "date": digest.date,
        "total_articles": digest.total_articles,
        "topics": [
            {
                "topic": td.topic,
                "articles": [_article_to_dict(a) for a in td.articles],
            }
            for td in digest.topics
        ],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    path = output_dir / f"{digest.date}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def render_index_json(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    dates = sorted(_existing_json_dates(output_dir), reverse=True)
    payload = {
        "dates": dates,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    path = output_dir / "index.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _existing_json_dates(output_dir: Path) -> list[str]:
    return [
        f.stem
        for f in output_dir.glob("*.json")
        if f.stem != "index" and DATE_RE.match(f.stem)
    ]
