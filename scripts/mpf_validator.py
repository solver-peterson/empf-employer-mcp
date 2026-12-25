#!/usr/bin/env python3
"""Backward-compatible CLI wrapper delegating to `empf_employer`."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from empf_employer.cli import main  # noqa: E402
from empf_employer.rules import (  # noqa: E402, F401
    MAX_MANDATORY_CONTRIBUTION,
    MAX_RELEVANT_INCOME,
    MIN_RELEVANT_INCOME,
    STATUTORY_RATE,
    calculate_monthly_mandatory,
    round_hkd,
)
from empf_employer.validator import validate_csv, write_normalized_csv  # noqa: E402, F401

if __name__ == "__main__":
    raise SystemExit(main())
