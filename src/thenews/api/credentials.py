from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ..ai.bedrock import CredentialsError, verify_aws_credentials

router = APIRouter(tags=["credentials"])

AWS_KEYS = ("AWS_REGION", "AWS_PROFILE", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "BEDROCK_MODEL_ID")


class CredentialsPayload(BaseModel):
    region: str = Field(default="us-east-1", min_length=1)
    mode: Literal["profile", "keys"]
    profile: str | None = None
    access_key_id: str | None = None
    secret_access_key: str | None = None
    session_token: str | None = None
    bedrock_model_id: str | None = None


def _read_env(env_path: Path) -> dict[str, str]:
    if not env_path.exists():
        return {}
    out: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, _, value = s.partition("=")
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def _write_env(env_path: Path, values: dict[str, str]) -> None:
    """Reescreve .env preservando linhas non-AWS_ e atualizando AWS_*."""
    existing_lines: list[str] = []
    if env_path.exists():
        existing_lines = env_path.read_text(encoding="utf-8").splitlines()

    kept: list[str] = []
    for line in existing_lines:
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            kept.append(line)
            continue
        key = s.partition("=")[0].strip()
        if key in AWS_KEYS:
            continue
        kept.append(line)

    new_lines = list(kept)
    if new_lines and new_lines[-1].strip():
        new_lines.append("")
    new_lines.append("# Credenciais AWS (gerenciadas pela UI)")
    for key in AWS_KEYS:
        if key in values and values[key]:
            new_lines.append(f"{key}={values[key]}")

    env_path.parent.mkdir(parents=True, exist_ok=True)
    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def _mask(key: str | None) -> str | None:
    if not key or len(key) < 8:
        return None
    return f"{key[:4]}...{key[-4:]}"


def _apply_to_environ(values: dict[str, str], cleared: list[str]) -> None:
    for k in cleared:
        os.environ.pop(k, None)
    for k, v in values.items():
        if v:
            os.environ[k] = v
        else:
            os.environ.pop(k, None)


@router.get("/credentials")
def get_status(request: Request) -> dict:
    env = _read_env(request.app.state.env_path)
    has_keys = bool(env.get("AWS_ACCESS_KEY_ID") and env.get("AWS_SECRET_ACCESS_KEY"))
    has_profile = bool(env.get("AWS_PROFILE"))
    mode: str | None = "keys" if has_keys else ("profile" if has_profile else None)
    return {
        "configured": bool(mode),
        "region": env.get("AWS_REGION", os.environ.get("AWS_REGION", "us-east-1")),
        "mode": mode,
        "profile": env.get("AWS_PROFILE") if has_profile else None,
        "access_key_preview": _mask(env.get("AWS_ACCESS_KEY_ID")) if has_keys else None,
        "bedrock_model_id": env.get("BEDROCK_MODEL_ID") or os.environ.get("BEDROCK_MODEL_ID"),
    }


@router.post("/credentials")
def save_credentials(payload: CredentialsPayload, request: Request) -> dict:
    if payload.mode == "profile":
        if not payload.profile:
            raise HTTPException(status_code=400, detail="Campo 'profile' obrigatório no modo profile.")
    else:
        if not payload.access_key_id or not payload.secret_access_key:
            raise HTTPException(
                status_code=400,
                detail="access_key_id e secret_access_key são obrigatórios no modo keys.",
            )

    snapshot = {k: os.environ.get(k) for k in AWS_KEYS}
    cleared = list(AWS_KEYS)
    new_values: dict[str, str] = {"AWS_REGION": payload.region}
    if payload.mode == "profile":
        new_values["AWS_PROFILE"] = payload.profile or ""
    else:
        new_values["AWS_ACCESS_KEY_ID"] = payload.access_key_id or ""
        new_values["AWS_SECRET_ACCESS_KEY"] = payload.secret_access_key or ""
        if payload.session_token:
            new_values["AWS_SESSION_TOKEN"] = payload.session_token
    if payload.bedrock_model_id:
        new_values["BEDROCK_MODEL_ID"] = payload.bedrock_model_id

    _apply_to_environ(new_values, cleared)
    try:
        identity = verify_aws_credentials(payload.region)
    except CredentialsError as e:
        for k, v in snapshot.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        raise HTTPException(status_code=400, detail=str(e)) from e

    _write_env(request.app.state.env_path, new_values)
    return {
        "ok": True,
        "identity": identity,
        "status": get_status(request),
    }


@router.delete("/credentials")
def delete_credentials(request: Request) -> dict:
    _write_env(request.app.state.env_path, {})
    for k in AWS_KEYS:
        os.environ.pop(k, None)
    return {"ok": True, "status": get_status(request)}
