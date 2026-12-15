#!/usr/bin/env bash
# Cross-platform install helper (Linux / macOS). Windows: use install.bat.
set -euo pipefail
cd "$(dirname "$0")"
python3 -m pip install -e ".[dev]"
echo "OK: agent-roomba installed. Try: agent-roomba doctor && agent-roomba dashboard"
