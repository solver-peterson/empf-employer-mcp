"""Vercel Python Serverless Function entrypoint for the Zero-PII Remote Streamable HTTP MCP."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from empf_employer.remote_http import RemoteMCPHTTPRequestHandler as handler  # noqa: E402, F401
