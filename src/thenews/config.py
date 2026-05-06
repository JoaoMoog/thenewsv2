from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .models import Topic


@dataclass
class Defaults:
    lookback_hours: int = 24
    max_articles_per_topic: int = 10
    languages: list[str] = None  # type: ignore[assignment]
    dedup_ttl_days: int = 30

    def __post_init__(self) -> None:
        if self.languages is None:
            self.languages = ["pt", "en"]


@dataclass
class Config:
    defaults: Defaults
    topics: list[Topic]


def load_config(path: Path) -> Config:
    with path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    defaults_raw = raw.get("defaults") or {}
    defaults = Defaults(
        lookback_hours=int(defaults_raw.get("lookback_hours", 24)),
        max_articles_per_topic=int(defaults_raw.get("max_articles_per_topic", 10)),
        languages=list(defaults_raw.get("languages", ["pt", "en"])),
        dedup_ttl_days=int(defaults_raw.get("dedup_ttl_days", 30)),
    )

    topics_raw = raw.get("topics") or []
    if not topics_raw:
        raise ValueError("config/topics.yaml: pelo menos um tópico precisa ser cadastrado")

    topics: list[Topic] = []
    for t in topics_raw:
        name = t.get("name")
        queries = t.get("queries") or []
        if not name or not queries:
            raise ValueError(f"Tópico inválido (precisa de name e queries): {t!r}")
        topics.append(
            Topic(
                name=name,
                queries=list(queries),
                languages=list(t.get("languages", defaults.languages)),
                max_articles=int(t.get("max_articles", defaults.max_articles_per_topic)),
            )
        )

    return Config(defaults=defaults, topics=topics)
