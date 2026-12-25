#!/usr/bin/env python3
"""Backward-compatible MCP stdio server entrypoint delegating to `empf_employer.mcp_server`."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from empf_employer.mcp_server import handle_request, main  # noqa: E402, F401

if __name__ == "__main__":
    raise SystemExit(main())
