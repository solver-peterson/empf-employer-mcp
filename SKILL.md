---
name: empf-employer-payroll-mcp
description: Help Hong Kong MPF employers and HR teams answer MPF/eMPF compliance questions via an offline knowledge base, validate monthly payroll CSVs locally with zero PII sent to cloud AI, and map validated rows into user-supplied blank templates for manual Bulk Upload on portal.empf.org.hk.
metadata:
  version: 0.3.0
  license: MIT
---

# eMPF Employer Payroll MCP (積金易僱主薪酬檢核與知識庫技能)

This skill connects Hong Kong employers and HR teams with AI assistants (Claude Desktop, Cursor, OpenCode, Codex, Antigravity) for **local-first, privacy-preserving eMPF Bulk Upload preparation and MPF compliance Q&A**.

## Non-Negotiable Rules

1. **Local Bulk Upload preparation only (no API / portal automation)**:
   - This project prepares, validates, and maps CSV files locally for **manual Bulk Upload** inside `portal.empf.org.hk`.
   - It does **not** connect to any eMPF API, **never** reverse-engineers private `portal.empf.org.hk` endpoints, **never** bypasses iAM Smart / OTP, and **never** redistributes gated technical specification PDFs.
2. **Privacy-first (zero employee PII database & zero PII in cloud prompts)**:
   - Never ask users to paste real employee HKIDs, bank accounts, names, or individual payroll rows into cloud AI chats.
   - Run `python3 -m empf_payroll` or the local MCP server (`python3 -m empf_payroll.mcp_server`) locally; allowlist anonymized output is the default.
3. **Human-in-the-loop statutory boundary**:
   - Consulting the offline MPF knowledge base, checking figures, and mapping CSVs locally are safe to assist with AI.
   - Uploading files, submitting remittance statements, enrolling/terminating employees, and paying MPF contributions **must always be reviewed and confirmed manually by an authorized human** inside `portal.empf.org.hk`.
4. **Never guess official template columns**:
   - Always inspect the user's own locally downloaded blank CSV template headers via `inspect_template_headers`, draft a local `.local.json` mapping profile stored outside Git, and confirm blank/manual fields before upload.

## Quick Workflow

1. **Answer employer / HR MPF questions** (e.g. when to contribute, exemptions, 60-day enrolment, 30-day holiday, `$7,100`/`$30,000` thresholds, contribution day extensions, error codes):
   - Use `search_employer_knowledge`, `list_employer_guides`, `get_employer_guide`, or MCP resources (`empf://guides/<guide_id>`).
   - Use `calculate_mpf` (with optional `start_date` + `period`) for exact `Decimal` figures and calendar-month 30-day holiday evaluation.
2. **Validate monthly payroll CSV locally (zero PII sent to AI)**:
   - Call `validate_payroll_csv` (or `python3 -m empf_payroll validate --input /path/to/payroll.csv --period 2026-12`).
   - Guide HR to fix any reported error codes and review advisory warnings.
3. **Map to user's blank template CSV locally**:
   - Inspect blank template headers (`inspect_template_headers`), draft/review a local `.local.json` profile (`draft_mapping_profile` → `validate_mapping_profile`), preview with `export_mapped_template_csv` (`dry_run: true`), then export (`dry_run: false`).
4. **Final manual upload**:
   - Remind the employer/HR to review blank/manual columns, verify totals, and upload & pay manually on `portal.empf.org.hk` on or before the statutory contribution day (10th of the following month).
