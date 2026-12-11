#!/usr/bin/env bash
# Swarmbly AI — start it and open it (macOS and Linux).
#   ./launch.sh                 start Ollama if needed, start the App, open the browser
#   ./launch.sh --background    the same, detached (log in .swarmbly/logs/app.log)
#   ./launch.sh --status | --stop | --logs | doctor | --help
# Uses the environment the installer made; if there is none, says how to install.
set -euo pipefail
cd "$(dirname "$0")"

venv_python() {
  local recorded=""
  if [[ -f .swarmbly/install.json ]]; then
    recorded="$(sed -n 's/.*"venv": *"\([^"]*\)".*/\1/p' .swarmbly/install.json | head -n1)"
  fi
  for venv in "$recorded" .venv .venv.nosync; do
    [[ -n "$venv" && -x "$venv/bin/python" && -x "$venv/bin/swarmbly-app" ]] && { echo "$venv/bin/python"; return 0; }
  done
  return 1
}

if ! PY="$(venv_python)"; then
  case "${LANG:-}" in
    es*) echo "Swarmbly no está instalado en esta carpeta. Instálalo primero:  ./install.sh" ;;
    *)   echo "Swarmbly is not installed in this folder. Install it first:  ./install.sh" ;;
  esac
  exit 1
fi

exec "$PY" installer/launch.py "$@"
