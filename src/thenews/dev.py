from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from .main import _find_project_root

RESET = "\033[0m"
BLUE = "\033[34m"
GREEN = "\033[32m"
YELLOW = "\033[33m"


def _check_port(port: int, label: str) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", port)) == 0:
            print(
                f"{YELLOW}[dev]{RESET} Porta {port} ({label}) já em uso.\n"
                f"  Encerre o processo existente e tente novamente.\n"
                f"  Windows: netstat -ano | findstr :{port}",
                flush=True,
            )
            sys.exit(1)


def _stream(proc: subprocess.Popen, prefix: str, color: str) -> None:
    assert proc.stdout is not None
    for line in iter(proc.stdout.readline, b""):
        sys.stdout.write(f"{color}[{prefix}]{RESET} {line.decode(errors='replace')}")
        sys.stdout.flush()


def main() -> None:
    root = _find_project_root(Path.cwd())
    web = root / "web"

    if not web.exists():
        print(f"{YELLOW}[dev]{RESET} Diretório web/ não encontrado em {root}.", flush=True)
        sys.exit(1)

    _check_port(8765, "API")

    if not (web / "node_modules").exists():
        print(f"{YELLOW}[dev]{RESET} node_modules não encontrado — rodando npm install...", flush=True)
        subprocess.run(["npm", "install"], cwd=web, shell=(os.name == "nt"), check=True)

    python = sys.executable

    api_env = {**os.environ, "PYTHONPATH": str(root / "src")}
    api = subprocess.Popen(
        [python, "-m", "thenews.api.server"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        cwd=root,
        env=api_env,
    )
    npm = subprocess.Popen(
        ["npm", "run", "dev"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        cwd=web,
        shell=(os.name == "nt"),
    )

    threading.Thread(target=_stream, args=(api, "api", BLUE), daemon=True).start()
    threading.Thread(target=_stream, args=(npm, "web", GREEN), daemon=True).start()

    print(
        f"\n{BLUE}[api]{RESET} http://127.0.0.1:8765  "
        f"{GREEN}[web]{RESET} http://localhost:5173"
        f"  (Ctrl+C para parar)\n",
        flush=True,
    )

    try:
        while True:
            if api.poll() is not None:
                print(f"\n{YELLOW}[dev]{RESET} API encerrou (código {api.returncode}). Parando web...", flush=True)
                npm.terminate()
                break
            if npm.poll() is not None:
                print(f"\n{YELLOW}[dev]{RESET} Web encerrou (código {npm.returncode}). Parando API...", flush=True)
                api.terminate()
                break
            time.sleep(1)
    except KeyboardInterrupt:
        print(f"\n{YELLOW}[dev]{RESET} Ctrl+C — encerrando ambos...", flush=True)
        api.terminate()
        npm.terminate()
    finally:
        try:
            api.wait(timeout=5)
        except subprocess.TimeoutExpired:
            api.kill()
        try:
            npm.wait(timeout=5)
        except subprocess.TimeoutExpired:
            npm.kill()
