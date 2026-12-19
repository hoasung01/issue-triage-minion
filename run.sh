#!/usr/bin/env bash
# One working example: triage the bundled sample issues.
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python triage_agent.py "$@"
