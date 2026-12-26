"""Zero-dependency Streamable HTTP Remote MCP server (Zero-PII subset only).

Designed for one-URL cloud hosting (e.g., Cloud Run, Vercel serverless `api/mcp.py`, or local HTTP):
  - Exposes ONLY the 7 stateless, Zero-PII tools + 12 public offline knowledge resources.
  - Strictly blocks all local file/CSV tools (returning JSON-RPC -32602 with PDPO guidance)
    so no employee payroll CSV or PII is ever uploaded to or processed by a remote server.
  - Enforces a 64 KB maximum POST body size and returns clean CORS & Streamable HTTP responses.
  - Optionally serves a static web directory only when `EMPF_WEB_DIR` is explicitly configured.
"""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlsplit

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
        "get_portal_entry_guide",
        "list_employer_guides",
        "get_employer_guide",
        "search_employer_knowledge",
    }
)

def _get_web_dir() -> Optional[Path]:
    raw = os.environ.get("EMPF_WEB_DIR", "").strip()
    if not raw:
        return None
    candidate = Path(raw)
    return candidate if candidate.is_dir() else None


_MCP_PATHS = frozenset({"/mcp", "/mcp/", "/mcp/employer", "/mcp/employer/"})
_SPA_ROUTES = frozenset({"/", "/calculator", "/new-hire", "/termination", "/personal"})
_MIME_TYPES: Dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
}
_SECURITY_HEADERS: Dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}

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


def _resolve_static_web_asset(raw_path: str) -> Optional[Tuple[int, Dict[str, str], bytes]]:
    """Safely resolve SPA routes and static web assets under EMPF_WEB_DIR, or return None if unhandled."""
    web_dir = _get_web_dir()
    if web_dir is None:
        return None
    normalized = raw_path if raw_path == "/" else raw_path.rstrip("/")
    web_root = web_dir.resolve()
    target: Optional[Path] = None

    if normalized in _SPA_ROUTES:
        candidate = (web_root / "index.html").resolve()
        if candidate.is_file():
            target = candidate
    elif raw_path == "/favicon.svg":
        candidate = (web_root / "favicon.svg").resolve()
        if candidate.is_file():
            target = candidate
    elif raw_path.startswith("/assets/"):
        rel = raw_path[len("/assets/"):]
        if not rel or "\x00" in rel:
            return _json_response(404, {"ok": False, "error": "Not found"})
        candidate = (web_root / "assets" / rel).resolve()
        try:
            in_root = os.path.commonpath([str(web_root / "assets"), str(candidate)]) == str(web_root / "assets")
        except ValueError:
            in_root = False
        if not in_root or not candidate.is_file():
            return _json_response(404, {"ok": False, "error": "Not found"})
        target = candidate
    else:
        return None

    if target is None:
        return _json_response(404, {"ok": False, "error": "Not found"})

    body = target.read_bytes()
    content_type = _MIME_TYPES.get(target.suffix.lower(), "application/octet-stream")
    headers = {
        **_SECURITY_HEADERS,
        "Content-Type": content_type,
        "Content-Length": str(len(body)),
        "Cache-Control": "no-cache",
    }
    return 200, headers, body


class RemoteMCPHTTPRequestHandler(BaseHTTPRequestHandler):
    """Stdlib BaseHTTPRequestHandler compatible with both local dev, Cloud Run, and Vercel."""

    def _send_tuple(self, status: int, headers: Dict[str, str], body: bytes, *, send_body: bool = True) -> None:
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        if send_body and body:
            self.wfile.write(body)

    def _dispatch(self) -> None:
        raw_path = unquote(urlsplit(self.path or "/").path or "/")
        if raw_path.startswith("/mcp/personal"):
            status, headers, resp_body = _json_response(
                404,
                {"ok": False, "error": "Personal MCP endpoint is not yet available."},
            )
            self._send_tuple(status, headers, resp_body, send_body=self.command != "HEAD")
            return

        if self.command in ("GET", "HEAD"):
            if raw_path in _MCP_PATHS:
                status, headers, resp_body = handle_http_mcp("GET", b"")
                self._send_tuple(status, headers, resp_body, send_body=self.command != "HEAD")
                return
            static_resp = _resolve_static_web_asset(raw_path)
            if static_resp is not None:
                status, headers, resp_body = static_resp
                self._send_tuple(status, headers, resp_body, send_body=self.command != "HEAD")
                return
            if raw_path == "/" and _get_web_dir() is None:
                status, headers, resp_body = handle_http_mcp("GET", b"")
                self._send_tuple(status, headers, resp_body, send_body=self.command != "HEAD")
                return
            status, headers, resp_body = _json_response(404, {"ok": False, "error": "Not found"})
            self._send_tuple(status, headers, resp_body, send_body=self.command != "HEAD")
            return

        if raw_path not in _MCP_PATHS and raw_path != "/":
            status, headers, resp_body = _json_response(404, {"ok": False, "error": "Not found"})
            self._send_tuple(status, headers, resp_body)
            return

        content_length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(min(content_length, MAX_HTTP_BODY_BYTES + 1)) if content_length > 0 else b""
        status, headers, resp_body = handle_http_mcp(self.command, body)
        self._send_tuple(status, headers, resp_body)

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch()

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


def create_http_server(host: str = "127.0.0.1", port: int = 8890) -> ThreadingHTTPServer:
    """Create a local ThreadingHTTPServer serving the Zero-PII Streamable HTTP MCP endpoint."""
    return ThreadingHTTPServer((host, port), RemoteMCPHTTPRequestHandler)


def serve_remote_http(host: str = "127.0.0.1", port: Optional[int] = None) -> int:
    """Run the Zero-PII Streamable HTTP MCP server until interrupted.

    Respects the PORT environment variable (Cloud Run standard) when port is omitted.
    """
    resolved_port = port if port is not None else int(os.environ.get("PORT", "8890"))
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
