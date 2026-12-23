#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Run before public exposure; nonzero exit means audit incomplete or vulnerabilities found.
docker compose build backend frontend
docker run --rm "$(docker compose images -q backend)" sh -c 'python -m pip check && python -m pip freeze > /tmp/runtime-requirements.txt && python -m pip install --no-cache-dir pip-audit && python -m pip_audit --strict -r /tmp/runtime-requirements.txt'
docker build --target build -t lokatsiya-tour-audit-ui ./frontend
docker run --rm lokatsiya-tour-audit-ui npm audit --audit-level=moderate
# Image/OS scanning and independent review remain separate tasks.
