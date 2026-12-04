#!/usr/bin/env bash
set -euo pipefail

echo "[1/2] Checking YAML policy file..."
test -f runbooks/default_policies.yaml

echo "[2/2] Running RunbookPilot pytest suite..."
cd api && python -m pytest -v
