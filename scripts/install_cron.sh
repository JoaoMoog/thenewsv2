#!/usr/bin/env bash
# Instala (idempotente) uma linha no crontab do usuário para rodar TheNews às 07:00.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_FILE="$PROJECT_ROOT/data/cron.log"
MARKER="# thenews-cron"

# Detecta o Python a usar: prefere .venv local, cai pra `python3` do sistema.
if [[ -x "$PROJECT_ROOT/.venv/bin/python" ]]; then
  PY="$PROJECT_ROOT/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PY="$(command -v python3)"
else
  echo "Não achei nenhum Python. Crie .venv ou instale python3." >&2
  exit 1
fi

CRON_LINE="0 7 * * * cd $PROJECT_ROOT && $PY -m thenews >> $LOG_FILE 2>&1 $MARKER"

mkdir -p "$PROJECT_ROOT/data"

current="$(crontab -l 2>/dev/null || true)"

if printf '%s\n' "$current" | grep -Fq "$MARKER"; then
  # Atualiza linha existente (caso o caminho tenha mudado).
  new="$(printf '%s\n' "$current" | grep -Fv "$MARKER")"
  printf '%s\n%s\n' "$new" "$CRON_LINE" | crontab -
  echo "Cron atualizado:"
else
  printf '%s\n%s\n' "$current" "$CRON_LINE" | crontab -
  echo "Cron instalado:"
fi

echo "  $CRON_LINE"
echo
echo "Conferir com: crontab -l | grep thenews"
echo "Logs em:      $LOG_FILE"
