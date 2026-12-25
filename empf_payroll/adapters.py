"""Local Bulk Upload preparation adapter for official eMPF employer workflows.

Scope & compliance boundary:
  - This open-source project prepares, validates, and maps local payroll CSVs for manual
    Bulk Upload inside `portal.empf.org.hk`.
  - It does NOT connect to any private eMPF web endpoint, does NOT automate iAM Smart / OTP,
    and does NOT include an accredited Direct API client.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Protocol, runtime_checkable

from .mapper import load_mapping_profile, map_to_template_csv
from .privacy import (
    check_overwrite_protection,
    serialize_mapping_result,
    serialize_validation_report,
)
from .validator import validate_csv


@runtime_checkable
class PayrollPreparationAdapter(Protocol):
    """Protocol for local payroll validation and preparation adapters."""

    channel_name: str

    def prepare_batch(
        self,
        *,
        input_path: Path,
        period: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Validate a payroll batch locally and return an anonymized summary."""
        ...


class LocalBulkUploadAdapter:
    """Concrete local-first adapter preparing CSV files for manual upload to portal.empf.org.hk."""

    channel_name = "official_bulk_upload_local"

    def prepare_batch(
        self,
        *,
        input_path: Path,
        period: Optional[str] = None,
    ) -> Dict[str, Any]:
        report = validate_csv(input_path, period=period)
        summary = serialize_validation_report(report, anonymize=True)
        summary["channel"] = self.channel_name
        summary["human_review_required"] = True
        return summary

    def export_mapped_batch(
        self,
        *,
        input_path: Path,
        profile_path: Path,
        output_path: Optional[Path] = None,
        template_path: Optional[Path] = None,
        period: Optional[str] = None,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        if not dry_run and output_path is not None:
            protected = [input_path, profile_path]
            if template_path is not None:
                protected.append(template_path)
            check_overwrite_protection(output_path, protected)

        profile = load_mapping_profile(profile_path)
        report = validate_csv(input_path, period=period)
        summary = serialize_validation_report(report, anonymize=True)
        summary["channel"] = self.channel_name
        summary["human_review_required"] = True

        if report.error_count > 0:
            summary["exported"] = False
            summary["reason"] = "Validation errors present; mapped CSV was not written."
            return summary

        result = map_to_template_csv(
            report,
            profile,
            output_path,
            template_path=template_path,
            dry_run=dry_run,
        )
        summary["exported"] = not dry_run
        summary["dry_run"] = dry_run
        if result.output_path is not None:
            summary["output_path"] = result.output_path
        summary["mapping"] = serialize_mapping_result(result)
        return summary
