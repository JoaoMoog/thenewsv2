from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from ..config import load_config
from ..storage.files import _atomic_write

router = APIRouter(tags=["config"])


class TopicPayload(BaseModel):
    name: str = Field(min_length=1)
    queries: list[str] = Field(min_length=1)
    languages: list[str] = Field(default_factory=list)
    max_articles: int = Field(default=10, ge=1, le=200)

    @field_validator("queries")
    @classmethod
    def queries_not_empty(cls, v: list[str]) -> list[str]:
        cleaned = [q.strip() for q in v if q.strip()]
        if not cleaned:
            raise ValueError("Cada tópico precisa de ao menos uma query.")
        return cleaned


class DefaultsPayload(BaseModel):
    lookback_hours: int = Field(default=24, ge=1, le=720)
    max_articles_per_topic: int = Field(default=10, ge=1, le=200)
    languages: list[str] = Field(default_factory=lambda: ["pt", "en"])
    dedup_ttl_days: int = Field(default=30, ge=1, le=365)


class ConfigPayload(BaseModel):
    defaults: DefaultsPayload
    topics: list[TopicPayload] = Field(min_length=1)

    @field_validator("topics")
    @classmethod
    def topics_not_empty(cls, v: list[TopicPayload]) -> list[TopicPayload]:
        if not v:
            raise ValueError("Pelo menos um tópico precisa ser cadastrado.")
        return v


def _config_path(request: Request) -> Path:
    return request.app.state.config_path


def _config_to_dict(config_path: Path) -> dict[str, Any]:
    cfg = load_config(config_path)
    return {
        "defaults": {
            "lookback_hours": cfg.defaults.lookback_hours,
            "max_articles_per_topic": cfg.defaults.max_articles_per_topic,
            "languages": cfg.defaults.languages,
            "dedup_ttl_days": cfg.defaults.dedup_ttl_days,
        },
        "topics": [
            {
                "name": t.name,
                "queries": t.queries,
                "languages": t.languages,
                "max_articles": t.max_articles,
            }
            for t in cfg.topics
        ],
    }


def _payload_to_yaml(payload: ConfigPayload) -> str:
    data: dict[str, Any] = {
        "defaults": {
            "lookback_hours": payload.defaults.lookback_hours,
            "max_articles_per_topic": payload.defaults.max_articles_per_topic,
            "languages": payload.defaults.languages,
            "dedup_ttl_days": payload.defaults.dedup_ttl_days,
        },
        "topics": [],
    }
    for t in payload.topics:
        topic: dict[str, Any] = {"name": t.name, "queries": t.queries}
        default_langs = payload.defaults.languages
        if sorted(t.languages) != sorted(default_langs):
            topic["languages"] = t.languages
        if t.max_articles != payload.defaults.max_articles_per_topic:
            topic["max_articles"] = t.max_articles
        data["topics"].append(topic)

    header = "# TheNews — configuração de temas.\n# Edite livremente ou use a UI. Cada tópico vira uma seção no digest diário.\n\n"
    return header + yaml.dump(data, allow_unicode=True, default_flow_style=False, sort_keys=False)


@router.get("/config")
def get_config(request: Request) -> dict:
    path = _config_path(request)
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Config não encontrado: {path}")
    try:
        return _config_to_dict(path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.put("/config")
def save_config(payload: ConfigPayload, request: Request) -> dict:
    path = _config_path(request)
    yaml_text = _payload_to_yaml(payload)
    _atomic_write(path, yaml_text)
    try:
        return _config_to_dict(path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Config gravado mas falhou ao reler: {e}") from e
