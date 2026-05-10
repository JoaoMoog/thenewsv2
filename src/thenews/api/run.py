from __future__ import annotations

import logging
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..ai.bedrock import CredentialsError
from ..main import run as run_pipeline

router = APIRouter(tags=["run"])
logger = logging.getLogger(__name__)

_runs: dict[str, dict[str, Any]] = {}
_runs_lock = threading.Lock()


class RunRequest(BaseModel):
    dry_run: bool = False
    date: str | None = None


def _set_run(run_id: str, **fields: Any) -> None:
    with _runs_lock:
        _runs.setdefault(run_id, {})
        _runs[run_id].update(fields)


def _execute(run_id: str, project_root, config_path, dry_run: bool, date: str | None) -> None:
    _set_run(run_id, status="running", started_at=datetime.now(timezone.utc).isoformat())
    try:
        path = run_pipeline(
            project_root=project_root,
            config_path=config_path,
            dry_run=dry_run,
            today=date,
        )
        _set_run(
            run_id,
            status="success",
            finished_at=datetime.now(timezone.utc).isoformat(),
            digest_path=str(path) if path else None,
        )
    except CredentialsError as e:
        logger.error("Pipeline falhou em creds: %s", e)
        _set_run(
            run_id,
            status="error",
            error_kind="credentials",
            error=str(e),
            finished_at=datetime.now(timezone.utc).isoformat(),
        )
    except Exception as e:
        logger.exception("Pipeline falhou")
        _set_run(
            run_id,
            status="error",
            error_kind="unknown",
            error=str(e),
            finished_at=datetime.now(timezone.utc).isoformat(),
        )


@router.post("/run")
def trigger_run(payload: RunRequest, request: Request) -> dict:
    project_root = request.app.state.project_root
    config_path = request.app.state.config_path
    if not config_path.exists():
        raise HTTPException(status_code=400, detail=f"Config não encontrado: {config_path}")

    run_id = uuid.uuid4().hex[:12]
    _set_run(
        run_id,
        id=run_id,
        status="queued",
        dry_run=payload.dry_run,
        date=payload.date,
        queued_at=datetime.now(timezone.utc).isoformat(),
    )

    thread = threading.Thread(
        target=_execute,
        args=(run_id, project_root, config_path, payload.dry_run, payload.date),
        daemon=True,
    )
    thread.start()
    return {"run_id": run_id, "status": "queued"}


@router.get("/run/{run_id}")
def get_run(run_id: str) -> dict:
    with _runs_lock:
        run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run não encontrada.")
    return run


@router.get("/run")
def list_runs() -> dict:
    with _runs_lock:
        runs = list(_runs.values())
    runs.sort(key=lambda r: r.get("queued_at", ""), reverse=True)
    return {"runs": runs[:50]}
