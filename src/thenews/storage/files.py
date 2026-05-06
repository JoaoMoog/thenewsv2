from __future__ import annotations

import json
import logging
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def _atomic_write(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(payload)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


class Storage:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.seen_path = data_dir / "seen.json"
        self.cache_dir = data_dir / "cache"
        self.digests_dir = data_dir / "digests"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.digests_dir.mkdir(parents=True, exist_ok=True)

    def load_seen(self) -> dict[str, dict[str, Any]]:
        if not self.seen_path.exists():
            return {}
        try:
            with self.seen_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return {}
            return data
        except (json.JSONDecodeError, OSError) as e:
            logger.warning("seen.json corrompido (%s) — começando do zero", e)
            return {}

    def save_seen(self, seen: dict[str, dict[str, Any]], ttl_days: int) -> None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=ttl_days)
        purged = {
            h: meta
            for h, meta in seen.items()
            if _parse_iso(meta.get("first_seen")) >= cutoff
        }
        _atomic_write(self.seen_path, json.dumps(purged, ensure_ascii=False, indent=2))

    def is_seen(self, seen: dict[str, dict[str, Any]], h: str) -> bool:
        return h in seen

    def mark_seen(
        self,
        seen: dict[str, dict[str, Any]],
        h: str,
        *,
        url: str,
        title: str,
        topic: str,
    ) -> None:
        if h in seen:
            return
        seen[h] = {
            "url": url,
            "title": title,
            "topic": topic,
            "first_seen": datetime.now(timezone.utc).isoformat(),
        }

    def cache_get(self, h: str) -> dict | None:
        path = self.cache_dir / f"{h}.json"
        if not path.exists():
            return None
        try:
            with path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return None

    def cache_set(self, h: str, payload: dict) -> None:
        path = self.cache_dir / f"{h}.json"
        _atomic_write(path, json.dumps(payload, ensure_ascii=False, indent=2))


def _parse_iso(s: str | None) -> datetime:
    if not s:
        return datetime.min.replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)
