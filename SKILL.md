---
name: empf-employer-mcp
description: Full-lifecycle Hong Kong MPF employer compliance assistant & local-first MCP toolkit covering new-hire 60-day enrolment & regime routing, exact Decimal calculations across 5 official MPF regimes (regular monthly/non-monthly, self-employed monthly/yearly, Industry Scheme casual daily scale), employee termination & 1 May 2025 offsetting checks, privacy-preserving Bulk Upload CSV validation & template mapping, and a source-pinned offline MPFA/Labour Dept knowledge base.
metadata:
  version: 0.5.0
  license: MIT
---

# eMPF Employer MCP (香港僱主強積金全周期合規技能)

Connects Hong Kong employers and HR teams with AI assistants (Claude Desktop, Cursor, OpenCode, Codex, Antigravity) for **local-first, privacy-preserving Hong Kong MPF full-lifecycle workflows**.

## Non-Negotiable Rules

1. **Local Bulk Upload preparation & compliance guidance only**:
   - Supports all 12 Hong Kong MPF trustees onboarded onto eMPF (Master Trust regular staff, Self-Employed, and Industry Scheme casual scale).
   - **ORSO schemes are explicitly NOT supported** — always direct ORSO questions to the ORSO administrator.
   - Never connects to any eMPF API, never reverse-engineers private `portal.empf.org.hk` endpoints, never bypasses iAM Smart / OTP, and never redistributes gated technical specification PDFs.
2. **Privacy-first (zero employee PII database & zero PII in cloud prompts)**:
   - Never ask users to paste real employee HKIDs, bank accounts, names, or individual payroll rows into cloud AI chats.
   - Run `python3 -m empf_employer` or `python3 -m empf_employer.mcp_server` locally; allowlist anonymized output is the default.
3. **Human-in-the-loop statutory boundary**:
   - Uploading files, submitting enrolments/remittance statements/terminations, and paying MPF contributions must always be reviewed and confirmed manually inside `portal.empf.org.hk`.
   - For legal characterization questions (e.g., executive vs. non-executive director's fees, exact SP/LSP dollar amounts), provide official MPFA/Labour Dept principles and remind the user to verify with their CPA / MPFA / Labour Department.

## Core Tools (`v0.4.0`)

- **Enrolment**: `check_new_hire_enrolment` (60-day deadline, age/exemption checks, 30-day holiday, regime routing)
- **Contributions**: `calculate_mpf` (`regular_monthly`, `regular_non_monthly`, `self_employed_monthly`, `self_employed_yearly`, `casual_industry`)
- **Termination**: `check_employee_termination` (reporting deadline, PILN/SP/LSP exclusions, 1 May 2025 offsetting transition)
- **Bulk Upload CSV Preparation**: `validate_payroll_csv`, `export_normalized_payroll_csv`, `inspect_template_headers`, `draft_mapping_profile`, `validate_mapping_profile`, `export_mapped_template_csv`
- **Source-Pinned Offline Knowledge Base**: `list_employer_guides`, `get_employer_guide`, `search_employer_knowledge`, plus MCP Resources (`empf://guides/<guide_id>`) and optional local `EMPF_EXTRA_KNOWLEDGE_DIR`
