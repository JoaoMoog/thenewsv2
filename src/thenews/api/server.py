from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from ..main import _find_project_root, _load_dotenv
from .config import router as config_router
from .credentials import router as credentials_router
from .digests import router as digests_router
from .run import router as run_router
from .summary import router as summary_router

logger = logging.getLogger(__name__)


def create_app(project_root: Path | None = None) -> FastAPI:
    project_root = project_root or _find_project_root(Path.cwd())
    _load_dotenv(project_root / ".env")

    app = FastAPI(title="TheNews", version="0.1.0")
    app.state.project_root = project_root
    app.state.data_dir = project_root / "data"
    app.state.digests_dir = app.state.data_dir / "digests"
    app.state.env_path = project_root / ".env"
    app.state.config_path = project_root / "config" / "topics.yaml"

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(digests_router, prefix="/api")
    app.include_router(credentials_router, prefix="/api")
    app.include_router(config_router, prefix="/api")
    app.include_router(run_router, prefix="/api")
    app.include_router(summary_router, prefix="/api")

    web_dist = project_root / "web" / "dist"
    if web_dist.exists():
        app.mount("/", StaticFiles(directory=str(web_dist), html=True), name="spa")
    else:
        @app.get("/")
        def _index() -> dict:
            return {
                "message": "TheNews API rodando. Build do frontend ainda não encontrado.",
                "build_path": str(web_dist),
                "hint": "Rode `cd web && npm install && npm run build` ou use `npm run dev` em paralelo.",
            }

    return app


def main(argv: list[str] | None = None) -> int:
    import uvicorn

    parser = argparse.ArgumentParser(prog="thenews-serve")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--reload", action="store_true")
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    project_root = _find_project_root(Path.cwd())
    logger.info("TheNews API em http://%s:%d (root: %s)", args.host, args.port, project_root)

    if args.reload:
        uvicorn.run("thenews.api.server:create_app", host=args.host, port=args.port, reload=True, factory=True)
    else:
        uvicorn.run(create_app(project_root), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
