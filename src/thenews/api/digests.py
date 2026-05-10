from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

router = APIRouter(tags=["digests"])

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _digests_dir(request: Request) -> Path:
    return request.app.state.digests_dir


@router.get("/digests")
def list_digests(request: Request) -> dict:
    digests_dir: Path = _digests_dir(request)
    if not digests_dir.exists():
        return {"dates": [], "generated_at": None}

    index_path = digests_dir / "index.json"
    if index_path.exists():
        try:
            return json.loads(index_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass

    dates = sorted(
        (f.stem for f in digests_dir.glob("*.json") if f.stem != "index" and DATE_RE.match(f.stem)),
        reverse=True,
    )
    return {"dates": dates, "generated_at": None}


@router.get("/digests/{date}")
def get_digest(date: str, request: Request) -> dict:
    if not DATE_RE.match(date):
        raise HTTPException(status_code=400, detail="Formato de data inválido (use YYYY-MM-DD).")
    path = _digests_dir(request) / f"{date}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Digest {date} não encontrado.")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        raise HTTPException(status_code=500, detail=f"Falha ao ler digest: {e}") from e
