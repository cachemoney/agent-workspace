#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SANDCASTLE_DIR="$ROOT/repositories/sandcastle"
CLI_BIN="$SANDCASTLE_DIR/dist/main.js"

if [[ ! -f "$CLI_BIN" ]]; then
  npm --prefix "$SANDCASTLE_DIR" run build
fi

if [[ $# -ge 1 && "$1" != -* && -d "$ROOT/repositories/$1" ]]; then
  REPO="$1"
  shift
  exec node "$CLI_BIN" logs --dir "$ROOT/repositories/$REPO/.sandcastle/logs" "$@"
fi

exec node "$CLI_BIN" logs "$@"
