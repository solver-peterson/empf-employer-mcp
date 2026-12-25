"""Allow running `python3 -m empf_employer ...` directly from repo root without installation."""

from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
