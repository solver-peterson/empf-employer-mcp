#!/usr/bin/env python3
"""
regulatory_watch.py — Zero-dependency Hong Kong MPFA / Labour Dept / Cap. 485 & 57 regulatory watcher.

Runs ONLY in maintainer CLI or scheduled GitHub Actions (NEVER called by the offline MCP server).
Never auto-edits legal text or statutory constants; outputs a structured JSON/Markdown audit report
so maintainers can review and verify any official amendment before updating code.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WATCHLIST = ROOT / "references" / "regulatory_watchlist.json"
_TAG_RE = re.compile(r"<script.*?</script>|<style.*?</style>|<[^>]+>", re.S | re.I)
_WS_RE = re.compile(r"\s+")


def load_watchlist(path: Path = DEFAULT_WATCHLIST) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not isinstance(data.get("sources"), list):
        raise ValueError("Invalid regulatory_watchlist.json structure")
    return data


def _strip_html(raw_html: str) -> str:
    text = _TAG_RE.sub(" ", raw_html)
    return _WS_RE.sub(" ", text).strip()


def evaluate_source_text(
    source: Dict[str, Any],
    *,
    page_text: Optional[str],
    http_status: Optional[int],
    fetch_error: Optional[str],
    today: date,
    max_age_days: int,
) -> Dict[str, Any]:
    """Evaluate one watchlist entry for staleness, reachability, and missing statutory markers."""
    verified_raw = str(source.get("last_verified", "")).strip()
    try:
        verified_dt = date.fromisoformat(verified_raw)
        age_days = (today - verified_dt).days
    except ValueError:
        age_days = max_age_days + 1

    alerts: List[str] = []
    if age_days > max_age_days:
        alerts.append(f"STALE_VERIFICATION ({age_days} days since {verified_raw}, max {max_age_days})")

    content_sha256: Optional[str] = None
    missing_markers: List[str] = []

    if fetch_error:
        alerts.append(f"FETCH_ERROR ({fetch_error})")
    elif http_status is not None and http_status != 200:
        alerts.append(f"HTTP_STATUS_{http_status}")
    elif page_text is not None:
        normalized = _strip_html(page_text)
        content_sha256 = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
        for marker in source.get("expected_markers") or []:
            if str(marker) not in normalized:
                missing_markers.append(str(marker))
        if missing_markers:
            alerts.append(f"MISSING_MARKERS ({', '.join(missing_markers)})")

    return {
        "id": source["id"],
        "authority": source.get("authority", ""),
        "title": source.get("title", ""),
        "url": source["url"],
        "last_verified": verified_raw,
        "age_days": age_days,
        "http_status": http_status,
        "content_sha256": content_sha256,
        "missing_markers": missing_markers,
        "linked_modules": list(source.get("linked_modules") or []),
        "needs_review": len(alerts) > 0,
        "alerts": alerts,
    }


def fetch_url_text(url: str, *, timeout: int = 15) -> Tuple[Optional[int], Optional[str], Optional[str]]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "empf-employer-mcp-regulatory-watch/0.4 (+https://github.com/solver-peterson/empf-employer-mcp)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            body = resp.read().decode("utf-8", errors="ignore")
            return int(status), body, None
    except urllib.error.HTTPError as exc:
        return int(exc.code), None, f"HTTP {exc.code}"
    except Exception as exc:
        return None, None, str(exc)


def run_watch(
    watchlist_path: Path = DEFAULT_WATCHLIST,
    *,
    offline_audit: bool = False,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    data = load_watchlist(watchlist_path)
    ref_date = today or date.today()
    max_age = int(data.get("max_verification_age_days", 90))

    results: List[Dict[str, Any]] = []
    for src in data["sources"]:
        if offline_audit:
            http_status, text, err = None, None, None
        else:
            http_status, text, err = fetch_url_text(src["url"])
        results.append(
            evaluate_source_text(
                src,
                page_text=text,
                http_status=http_status,
                fetch_error=err,
                today=ref_date,
                max_age_days=max_age,
            )
        )

    flagged = [r for r in results if r["needs_review"]]
    return {
        "ok": len(flagged) == 0,
        "offline_audit": offline_audit,
        "checked_date": ref_date.isoformat(),
        "total_sources": len(results),
        "flagged_count": len(flagged),
        "results": results,
    }


def render_markdown_report(report: Dict[str, Any]) -> str:
    lines = [
        f"## Hong Kong MPF / Labour Law Regulatory Watch ({report['checked_date']})",
        "",
        f"- **Mode**: {'Offline staleness audit' if report['offline_audit'] else 'Live public URL check'}",
        f"- **Sources checked**: {report['total_sources']}",
        f"- **Sources needing human review**: **{report['flagged_count']}**",
        "",
        "| Source ID | Authority | Last Verified | Status | Alerts | Linked Modules |",
        "|---|---|---|---|---|---|",
    ]
    for item in report["results"]:
        status = "REVIEW REQUIRED" if item["needs_review"] else "OK"
        alerts = "; ".join(item["alerts"]) if item["alerts"] else "-"
        mods = ", ".join(f"`{m}`" for m in item["linked_modules"])
        lines.append(
            f"| [{item['id']}]({item['url']}) | {item['authority']} | {item['last_verified']} | "
            f"{status} | {alerts} | {mods} |"
        )
    lines.extend(
        [
            "",
            "> **Reminder**: Never auto-merge legal rule changes. Verify every statutory figure against MPFA, Labour Department, and Hong Kong e-Legislation (Cap. 485 / Cap. 57) before updating `empf_employer/rules.py`, `empf_employer/knowledge.py`, and `references/regulatory_watchlist.json`.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Hong Kong MPFA / Labour Dept / e-Legislation watchlist.")
    parser.add_argument("--watchlist", default=str(DEFAULT_WATCHLIST), help="Path to regulatory_watchlist.json.")
    parser.add_argument("--offline-audit", action="store_true", help="Skip network calls; verify schema & staleness only.")
    parser.add_argument("--markdown-out", help="Optional path to write a Markdown summary report.")
    args = parser.parse_args()

    report = run_watch(Path(args.watchlist), offline_audit=args.offline_audit)
    if args.markdown_out:
        Path(args.markdown_out).write_text(render_markdown_report(report), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
