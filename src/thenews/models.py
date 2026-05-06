from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Topic:
    name: str
    queries: list[str]
    languages: list[str]
    max_articles: int


@dataclass
class Article:
    hash: str
    title: str
    url: str
    source: str
    published_at: Optional[datetime]
    language: str
    topic: str
    raw_summary: str = ""
    ai_summary: list[str] = field(default_factory=list)
    relevance: float = 0.0
    cluster_size: int = 1
    alternates: list[dict] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class TopicDigest:
    topic: str
    articles: list[Article]


@dataclass
class Digest:
    date: str
    topics: list[TopicDigest]
    total_articles: int
