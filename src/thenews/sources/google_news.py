from __future__ import annotations

import hashlib
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Iterable
from urllib.parse import quote_plus, urlparse, urlunparse

import feedparser
import httpx

from ..models import Article, Topic

logger = logging.getLogger(__name__)

LANG_TO_REGION = {
    "pt": ("pt-BR", "BR"),
    "en": ("en-US", "US"),
    "es": ("es-419", "MX"),
    "fr": ("fr", "FR"),
    "de": ("de", "DE"),
    "it": ("it", "IT"),
}

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "gclid", "fbclid"}


def _build_rss_url(query: str, language: str) -> str:
    hl, gl = LANG_TO_REGION.get(language, ("en-US", "US"))
    ceid = f"{gl}:{hl.split('-')[0]}"
    return (
        "https://news.google.com/rss/search"
        f"?q={quote_plus(query)}&hl={hl}&gl={gl}&ceid={ceid}"
    )


def _normalize_url(url: str) -> str:
    try:
        p = urlparse(url)
        # remove query string e fragmento (Google News redireciona com tracking)
        cleaned = urlunparse((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), "", "", ""))
        return cleaned or url
    except Exception:
        return url


def _normalize_title(title: str) -> str:
    title = re.sub(r"\s+-\s+[^-]+$", "", title)  # remove " - Veículo" do final
    title = re.sub(r"\s+", " ", title).strip().lower()
    return title


def article_hash(url: str, title: str) -> str:
    payload = f"{_normalize_url(url)}|{_normalize_title(title)}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:24]


def _parse_published(entry) -> datetime | None:
    for attr in ("published_parsed", "updated_parsed"):
        t = getattr(entry, attr, None)
        if t:
            try:
                return datetime(*t[:6], tzinfo=timezone.utc)
            except Exception:
                pass
    return None


def _extract_source(entry) -> str:
    src = getattr(entry, "source", None)
    if src:
        title = getattr(src, "title", None) or src.get("title") if isinstance(src, dict) else None
        if title:
            return title
    title = getattr(entry, "title", "")
    m = re.search(r"\s-\s([^-]+)$", title)
    return m.group(1).strip() if m else "Google News"


def fetch_topic(
    topic: Topic,
    lookback_hours: int,
    *,
    client: httpx.Client | None = None,
) -> list[Article]:
    own_client = client is None
    if own_client:
        client = httpx.Client(timeout=20.0, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
    seen_hashes: set[str] = set()
    articles: list[Article] = []

    try:
        for query in topic.queries:
            for lang in topic.languages:
                url = _build_rss_url(query, lang)
                try:
                    resp = client.get(url)
                    resp.raise_for_status()
                except httpx.HTTPError as e:
                    logger.warning("Falha ao baixar feed (%s, %s): %s", query, lang, e)
                    continue

                feed = feedparser.parse(resp.content)
                for entry in feed.entries:
                    title = getattr(entry, "title", "").strip()
                    link = getattr(entry, "link", "").strip()
                    if not title or not link:
                        continue
                    published = _parse_published(entry)
                    if published and published < cutoff:
                        continue
                    h = article_hash(link, title)
                    if h in seen_hashes:
                        continue
                    seen_hashes.add(h)
                    articles.append(
                        Article(
                            hash=h,
                            title=title,
                            url=link,
                            source=_extract_source(entry),
                            published_at=published,
                            language=lang,
                            topic=topic.name,
                            raw_summary=getattr(entry, "summary", "")[:500],
                        )
                    )
    finally:
        if own_client:
            client.close()

    return articles


def fetch_all(topics: Iterable[Topic], lookback_hours: int) -> list[Article]:
    out: list[Article] = []
    with httpx.Client(timeout=20.0, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        for topic in topics:
            logger.info("Buscando tópico: %s", topic.name)
            out.extend(fetch_topic(topic, lookback_hours, client=client))
    return out
