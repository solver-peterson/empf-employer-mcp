---
name: empf-employer-payroll-mcp
description: Help Hong Kong MPF employers and payroll developers connect payroll workflows to the official eMPF (積金易) Platform using official channels only (Standardized Bulk Upload templates and accredited Payroll API onboarding), with local-first privacy protection and deterministic statutory validation.
metadata:
  version: 0.1.0
  license: MIT
---

# eMPF Employer Payroll MCP (積金易僱主 AI 連接技能)

This skill connects Hong Kong employers, HR teams, and payroll developers with AI coding assistants (Claude Code, Codex, OpenCode, Cursor, Antigravity) for **official, compliant eMPF (積金易) employer workflows**.

## Non-Negotiable Rules

1. **Official channels only**:
   - Prefer **Standardized Data Files / Bulk Upload** (official `.xlsx` / `.csv` templates downloaded from `portal.empf.org.hk`) for SME employers — no API certification required.
   - Use **Direct API Integration** only through the official MPFA/eMPF onboarding flow: Request Technical Specifications eForm → Payroll Sandbox → Mandatory API Integration Test.
   - **Never** reverse-engineer private `portal.empf.org.hk` endpoints, automate iAM Smart / OTP bypasses, or redistribute gated official technical specification PDFs.
2. **Privacy-first (zero employee PII in cloud prompts)**:
   - Never ask users to paste real employee HKIDs, bank accounts, names, or individual payroll rows into cloud AI chats.
   - Run `scripts/mpf_validator.py` **locally** on the user's machine and pass `--anonymize-summary` when sharing validation results with an AI assistant.
3. **Human-in-the-loop statutory boundary**:
   - Preparing, checking, and normalizing remittance data is safe to automate locally.
   - Uploading files, submitting remittance statements, enrolling/terminating employees, and paying MPF contributions **must always be reviewed and confirmed by an authorized human** inside the official eMPF portal or an accredited payroll system.
4. **Always verify active template version & statutory rules**:
   - Before generating final upload files, ask the user to download the latest official Simplified/Standardized Template from `portal.empf.org.hk`.
   - Read [references/official-channels.md](./references/official-channels.md) for onboarding steps and [references/mpf-rules.md](./references/mpf-rules.md) for statutory calculation thresholds and edge-case caveats (e.g., 30-day new-hire employee contribution holiday).

## Quick Workflow

### Mode A — SME Employer Bulk Upload Preparation (Local-First)

1. Confirm the user has exported a monthly payroll CSV locally (do NOT ask them to paste raw rows).
2. Run the local validator with anonymized output:
   ```bash
   python3 scripts/mpf_validator.py validate \
     --input /path/to/payroll.csv \
     --period 2026-12 \
     --anonymize-summary
   ```
3. Review every reported error code and warning (especially `NEW_HIRE_HOLIDAY_REVIEW`, `MISSING_FIELD`, `INVALID_STATUS`, and `CONTRIBUTION_MISMATCH`).
4. Once clean, run `--emit-normalized /path/to/checked.csv` locally to produce a verified working CSV, then map it into the **latest official eMPF Excel/CSV template** downloaded from `portal.empf.org.hk`.
5. Remind the user to perform final review and submission manually on or before the statutory contribution day (10th of the following month for regular monthly-paid employees).

### Mode B — Enterprise / Payroll Vendor Official API Onboarding

Read [references/official-channels.md](./references/official-channels.md) and guide the user through:
1. Requesting the official *Technical Specifications for HR Systems and Payroll Software Solutions* via MPFA's eForm.
2. Registering for the **eMPF Payroll Sandbox** to validate OAuth tokens, schemas, and error handling.
3. Passing the **mandatory scenario-based API Integration Test** before connecting to production.
4. Keeping all client secrets, certificates, and received specification documents strictly outside public Git repositories.

## Scope & Disclaimer

- This skill is an **unofficial, independent open-source helper** — it is not affiliated with, endorsed by, or maintained by MPFA or eMPF Platform Company Limited.
- Calculation helpers cover standard monthly-paid regular employees (`$7,100` / `$30,000` / `5%`). Special categories (casual employees, industry schemes, bi-weekly/daily pay cycles, VC/TVC, or statutory amendments after 2026) require independent payroll/trustee verification.
