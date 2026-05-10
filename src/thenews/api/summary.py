from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from ..ai.bedrock import BedrockClient, CredentialsError

router = APIRouter()
logger = logging.getLogger(__name__)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _digest_path(request: Request, date: str) -> Path:
    return request.app.state.digests_dir / f"{date}.json"


def _summary_path(request: Request, date: str) -> Path:
    return request.app.state.digests_dir / f"{date}-summary.json"


@router.get("/digests/{date}/summary")
def get_summary(date: str, request: Request):
    if not _DATE_RE.match(date):
        raise HTTPException(status_code=400, detail="Data inválida. Use YYYY-MM-DD.")
    path = _summary_path(request, date)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Resumo não gerado ainda. Use POST para gerar.")
    return json.loads(path.read_text(encoding="utf-8"))


@router.post("/digests/{date}/summarize")
def generate_summary(date: str, request: Request):
    if not _DATE_RE.match(date):
        raise HTTPException(status_code=400, detail="Data inválida. Use YYYY-MM-DD.")

    digest_file = _digest_path(request, date)
    if not digest_file.exists():
        raise HTTPException(status_code=404, detail=f"Digest {date} não encontrado.")

    digest = json.loads(digest_file.read_text(encoding="utf-8"))

    # Build slim topics structure for the prompt
    topics: list[dict] = []
    for t in digest.get("topics", []):
        articles = []
        for a in t.get("articles", []):
            if a.get("error"):
                continue
            articles.append(
                {
                    "title": a.get("title", ""),
                    "ai_summary": a.get("ai_summary") or [],
                    "relevance": a.get("relevance", 0),
                }
            )
        if articles:
            topics.append({"topic": t["topic"], "articles": articles})

    if not topics:
        raise HTTPException(status_code=422, detail="Digest não tem artigos processados para resumir.")

    region = os.environ.get("AWS_REGION", "us-east-1")
    try:
        client = BedrockClient(region=region)
        result = client.summarize_digest(topics)
    except CredentialsError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        logger.exception("Erro ao gerar resumo do digest %s", date)
        raise HTTPException(status_code=500, detail=f"Erro ao chamar Bedrock: {e}") from e

    summary = {
        "date": date,
        "headline": result["headline"],
        "key_points": result["key_points"],
        "topic_summaries": result["topic_summaries"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    summary_path = _summary_path(request, date)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    return summary
