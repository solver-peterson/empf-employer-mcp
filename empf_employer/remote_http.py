"""Zero-dependency Streamable HTTP Remote MCP server (Zero-PII subset only).

Designed for one-URL cloud hosting (e.g., Vercel serverless `api/mcp.py` or local HTTP):
  - Exposes ONLY the 6 stateless, Zero-PII tools + 12 public offline knowledge resources.
  - Strictly blocks all local file/CSV tools (returning JSON-RPC -32602 with PDPO guidance)
    so no employee payroll CSV or PII is ever uploaded to or processed by a remote server.
  - Enforces a 64 KB maximum POST body size and returns clean CORS & Streamable HTTP responses.
"""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple

from . import __version__
from .knowledge import get_all_guides
from .mcp_server import DEFAULT_PROTOCOL_VERSION, handle_request
from .rules import STATUTORY_BASIS_AS_OF, get_staleness_warning

REMOTE_SERVER_NAME = "empf-employer-mcp-remote"
MAX_HTTP_BODY_BYTES = 65536

# Strict allowlist: ONLY stateless, zero-PII tools are allowed on the remote HTTP endpoint.
REMOTE_ZERO_PII_TOOL_NAMES = frozenset(
    {
        "calculate_mpf",
        "check_new_hire_enrolment",
        "check_employee_termination",
        "list_employer_guides",
        "get_employer_guide",
        "search_employer_knowledge",
    }
)

_CORS_HEADERS: Dict[str, str] = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version",
    "Cache-Control": "no-store",
}


def handle_remote_jsonrpc(req: Any) -> Optional[Dict[str, Any]]:
    """Process one JSON-RPC 2.0 request strictly under the Zero-PII remote allowlist."""
    return handle_request(
        req,
        allowed_tools=REMOTE_ZERO_PII_TOOL_NAMES,
        server_name=REMOTE_SERVER_NAME,
    )


def get_remote_health_payload() -> Dict[str, Any]:
    """Return public discovery & health metadata for GET requests."""
    return {
        "ok": True,
        "name": REMOTE_SERVER_NAME,
        "version": __version__,
        "mode": "remote_zero_pii_streamable_http",
        "protocol_version": DEFAULT_PROTOCOL_VERSION,
        "endpoints": ["/mcp/employer", "/mcp"],
        "repository": "https://github.com/solver-peterson/empf-employer-mcp",
        "statutory_basis_as_of": STATUTORY_BASIS_AS_OF,
        "staleness_warning": get_staleness_warning(),
        "tools_count": len(REMOTE_ZERO_PII_TOOL_NAMES),
        "tools": sorted(REMOTE_ZERO_PII_TOOL_NAMES),
        "resources_count": len(get_all_guides()),
        "privacy_guarantee": (
            "Stateless Zero-PII endpoint. Local CSV validation and template mapping tools "
            "are intentionally disabled on remote HTTP for Hong Kong PDPO protection; "
            "use the local uvx/stdio MCP server for payroll files."
        ),
    }


def _json_response(status: int, payload: Any) -> Tuple[int, Dict[str, str], bytes]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        **_CORS_HEADERS,
        "Content-Type": "application/json; charset=utf-8",
        "Content-Length": str(len(body)),
    }
    return status, headers, body


def handle_http_mcp(
    method: str,
    body_bytes: bytes = b"",
) -> Tuple[int, Dict[str, str], bytes]:
    """Framework-agnostic Streamable HTTP handler returning (status, headers, body)."""
    m = (method or "").upper()
    if m == "OPTIONS":
        return 204, {**_CORS_HEADERS, "Content-Length": "0"}, b""
    if m == "DELETE":
        return 204, {**_CORS_HEADERS, "Content-Length": "0"}, b""
    if m == "GET":
        return _json_response(200, get_remote_health_payload())
    if m != "POST":
        return _json_response(405, {"ok": False, "error": f"Method not allowed: {m}"})

    if len(body_bytes) > MAX_HTTP_BODY_BYTES:
        return _json_response(
            413,
            {
                "jsonrpc": "2.0",
                "id": None,
                "error": {
                    "code": -32600,
                    "message": f"Payload exceeds {MAX_HTTP_BODY_BYTES} bytes limit (do not upload CSV files to remote endpoint).",
                },
            },
        )

    try:
        parsed = json.loads(body_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _json_response(
            400,
            {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            },
        )

    if isinstance(parsed, list):
        if len(parsed) == 0:
            return _json_response(
                400,
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32600, "message": "Invalid Request: empty batch"},
                },
            )
        responses: List[Dict[str, Any]] = []
        for item in parsed:
            resp = handle_remote_jsonrpc(item)
            if resp is not None:
                responses.append(resp)
        if not responses:
            return 202, {**_CORS_HEADERS, "Content-Length": "0"}, b""
        return _json_response(200, responses)

    resp = handle_remote_jsonrpc(parsed)
    if resp is None:
        return 202, {**_CORS_HEADERS, "Content-Length": "0"}, b""
    return _json_response(200, resp)


class RemoteMCPHTTPRequestHandler(BaseHTTPRequestHandler):
    """Stdlib BaseHTTPRequestHandler compatible with both local dev and Vercel Python runtime."""

    def _dispatch(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(min(content_length, MAX_HTTP_BODY_BYTES + 1)) if content_length > 0 else b""
        status, headers, resp_body = handle_http_mcp(self.command, body)
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        if resp_body:
            self.wfile.write(resp_body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._dispatch()

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch()

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch()

    def do_DELETE(self) -> None:  # noqa: N802
        self._dispatch()

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Suppress default request logging to avoid accidentally printing query/headers.
        return


def create_http_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """Create a local ThreadingHTTPServer serving the Zero-PII Streamable HTTP MCP endpoint."""
    return ThreadingHTTPServer((host, port), RemoteMCPHTTPRequestHandler)


def serve_remote_http(host: str = "127.0.0.1", port: Optional[int] = None) -> int:
    """Run the Zero-PII Streamable HTTP MCP server until interrupted.

    Respects the PORT environment variable (Cloud Run standard) when port is omitted.
    """
    resolved_port = port if port is not None else int(os.environ.get("PORT", "8765"))
    server = create_http_server(host=host, port=resolved_port)
    actual_host, actual_port = server.server_address[:2]
    print(
        f"{REMOTE_SERVER_NAME} v{__version__} listening on http://{actual_host}:{actual_port}/mcp/employer",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
