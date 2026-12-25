# Official eMPF Employer Bulk Upload Reference

All URLs and notes below are grounded in public `empf.org.hk` and `mpfa.org.hk` pages (verified December 2026). Always verify live portal announcements before filing.

## Scope of This Open-Source Project

This repository focuses strictly on **local-first Bulk Upload preparation** for Hong Kong employers and HR teams:
- Offline MPFA/eMPF employer knowledge base (`empf_employer/knowledge.py`)
- Exact `Decimal` statutory validation & allowlist anonymization (`empf_employer/rules.py`, `validator.py`, `privacy.py`)
- Extensible local CSV template header inspection, profile drafting & mapping (`empf_employer/mapper.py`)

This project does **not** include any Direct API client, does **not** connect to `portal.empf.org.hk`, and does **not** bypass iAM Smart (智方便) or OTP.

## Public Official Bulk Upload Templates (Regular Employees)

Public eMPF guidance advertises the following templates for preparing monthly remittance statements, enrolments (`N`), and terminations (`T`):
- **Simplified Template v1.5.1 (WITH Built-in Checking)** — recommended by eMPF for most employers; highlights mandatory fields dynamically, provides real-time format hints, generates upload CSVs, and supports error-report import.
- **Standard Template v1.5.1 (WITH Built-in Checking)** — basic format checks and CSV generation.
- **Standard Template v1.5.1 (WITHOUT Built-in Checking)** — plain Excel format without macros.

Always download the latest active template version directly inside [eMPF Employer Portal](https://portal.empf.org.hk/) before preparing production files. Never commit downloaded official `.xlsx`/`.xlsm` templates or private `.local.json` mapping profiles containing employer account numbers into public Git repositories.

## Public Reference URLs

- eMPF Official Website: `https://www.empf.org.hk/`
- eMPF Employer Portal: `https://portal.empf.org.hk/`
- eMPF Bulk Upload & Payroll Integration Overview (EN): `https://www.empf.org.hk/system-integration/hrsystem_payroll_integration?language_id=1`
- eMPF Bulk Upload & Payroll Integration Overview (繁中): `https://www.empf.org.hk/system-integration/hrsystem_payroll_integration?language_id=5377681`
- MPFA Official Website: `https://www.mpfa.org.hk/`
