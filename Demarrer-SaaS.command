#!/bin/zsh
set -eu
cd -- "$(dirname -- "$0")"
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
if ! .venv/bin/python -c 'import waitress, reportlab' 2>/dev/null; then
  .venv/bin/python -m pip install -r requirements.txt
fi
export SAAS_ORIGIN=http://127.0.0.1:8767
export SAAS_HOST=127.0.0.1
export SAAS_REGISTRATION=open
export PORT=8767
open "$SAAS_ORIGIN/login"
print 'Gestrivo — Conçu par Devma Digital Studio'
exec .venv/bin/python saas_wsgi.py
