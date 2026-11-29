#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
uv run --frozen --python 3.12 python -m unittest -q test_audit
uv run --frozen --python 3.12 python audit.py
