#!/usr/bin/env python3
"""Backward-compatible CLI wrapper delegating to `empf_employer`."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from empf_employer.cli import main  # noqa: E402
from empf_employer.mapper import (  # noqa: E402, F401
    SUPPORTED_SOURCE_FIELDS,
    TemplateMappingError,
    draft_mapping_profile,
    inspect_csv_template,
    load_mapping_profile,
    map_to_template_csv,
    validate_mapping_profile,
)
from empf_employer.models import TemplateProfile  # noqa: E402, F401

if __name__ == "__main__":
    raise SystemExit(main())
