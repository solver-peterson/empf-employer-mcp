# eMPF Employer Payroll MCP (`empf-employer-payroll-mcp`)

**English** | [繁體中文](./README.zh-Hant.md) | [简体中文](./README.zh-Hans.md)

[![Tests](https://github.com/pppan2003/empf-employer-payroll-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/pppan2003/empf-employer-payroll-mcp/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-brightgreen.svg)](#quick-start)

An open-source, **local-first, privacy-preserving** Hong Kong MPF payroll validator, extensible CSV template mapper, offline Employer/HR MPF Knowledge Base, and zero-dependency MCP Server built for **manual Bulk Upload on the official eMPF (積金易) Portal**.

> **Honest Scope & Disclaimer**: This is an independent, unofficial open-source tool and is **not** affiliated with, endorsed by, or maintained by MPFA or eMPF Platform Company Limited. It works **100% locally** to help employers check payroll figures, learn MPF rules, and prepare CSV files for manual Bulk Upload on `portal.empf.org.hk`. It does **not** connect to any eMPF API, does **not** reverse-engineer private `portal.empf.org.hk` endpoints, does **not** bypass iAM Smart (智方便) or OTP, and does **not** store employee PII in any database.

---

## What It Actually Does for Hong Kong Employers & HR

1. **Built-in Offline Employer & HR MPF Knowledge Base (MCP Tools + MCP Resources)**
   - Employers and HR teams can ask plain-language questions in **English, Traditional Chinese, Simplified Chinese, or everyday Cantonese** (e.g., *"When must we contribute / who is exempt?"*, *"幾時要供？幾時唔使供？"*, *"30-day new-hire holiday"*, *"What if salary is below $7,100?"*, *"Contribution day & 5% late surcharge"*, *"How to fix error code `ER_CONTRIBUTION_MISMATCH`?"*).
   - Grounded strictly in verified public MPFA (`mpfa.org.hk`) and eMPF (`empf.org.hk`) rules — works offline with zero hallucinated URLs or fabricated schemas.
2. **Deterministic Local Payroll Validation (`Decimal`, `ROUND_HALF_UP`)**
   - Checks HK$7,100 / HK$30,000 bands, 5% rate, HK$1,500 cap, real calendar dates, cross-field date logic (`termination_date >= start_date`), 30-day new-hire contribution holiday calendar-month math, optional voluntary contributions (`ERVC`/`EEVC`), flexible Hong Kong HR header aliases (`Staff No`, `Relevant Income (HKD)`, `ERMC`, `EEMC`, etc.), and CSV formula-injection warnings.
3. **Zero-PII-Database & Allowlist Anonymization (PDPO-Friendly)**
   - Stateless by design — **no employee database is created or stored**.
   - AI assistants receive only aggregate totals, counts, due-date notes, and row error codes: **zero employee IDs, zero names, zero HKIDs, zero individual salaries, and zero static employer account values**.
4. **Extensible CSV Template Mapper for Official Bulk Upload**
   - Inspects *only* the header row of your locally downloaded blank CSV template (never reading data rows), auto-drafts a human-reviewable `.local.json` mapping profile, validates alignment, and atomically exports upload-ready CSVs aligned to your template's exact headers, date format, amount format, and contribution-holiday blank `EEMC` rules.
   - Final review, upload, and payment are always performed manually by an authorized human on `portal.empf.org.hk`.

---

## Quick Start

Requires only **Python 3.9+** with **zero third-party dependencies**:

```bash
# 1. Ask the built-in offline HK Employer MPF Knowledge Base
python3 -m empf_payroll ask "幾時要供 唔使供 60日"
python3 -m empf_payroll guides --id new-hire-60-and-30-days

# 2. Calculate statutory monthly MPF (including optional 30-day new-hire holiday check)
python3 -m empf_payroll calc --income 20000 --start-date 2026-01-16 --period 2026-02

# 3. Validate a local payroll CSV (flexible HK HR header aliases; anonymized by default)
python3 -m empf_payroll validate \
  --input examples/sample_payroll_aliases.csv \
  --period 2026-12

# 4. Inspect ONLY the header row of your blank target CSV template (zero data rows read)
python3 -m empf_payroll inspect-template \
  --template examples/sample_target_template.csv

# 5. Generate a local mapping profile draft from your blank template headers
python3 -m empf_payroll draft-profile \
  --template examples/sample_target_template.csv \
  --name my-local-empf-profile \
  --output /tmp/my_profile.local.json

# 6. Dry-run and export mapped CSV aligned to your template (never overwrites source files)
python3 -m empf_payroll map \
  --input examples/sample_payroll_aliases.csv \
  --profile examples/sample_mapping_profile.json \
  --template examples/sample_target_template.csv \
  --period 2026-12 \
  --output /tmp/mapped_2026-12.csv

# 7. Run the zero-dependency JSON-RPC 2.0 stdio MCP server
python3 -m empf_payroll.mcp_server
# Backward-compatible wrapper also supported: python3 scripts/mcp_server.py

# 8. Run full offline unit tests
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

---

## MCP Capabilities Exposed (`v0.3.0`)

Configure in Claude Desktop, Cursor, OpenCode, Codex, or Antigravity using [mcp_config.example.json](./mcp_config.example.json).

### MCP Tools (10)

| MCP Tool | Purpose | Privacy Guarantee |
|---|---|---|
| `list_employer_guides` | List all offline HK MPF/eMPF employer & HR guides | Offline public rules |
| `get_employer_guide` | Read a full guide by `guide_id` | Offline public rules |
| `search_employer_knowledge` | Search guides in EN / 繁中 / 简中 / Cantonese terms | Offline public rules |
| `calculate_mpf` | Exact `Decimal` ERMC/EEMC calculation + 30-day calendar-month holiday check | Stateless; stores nothing |
| `validate_payroll_csv` | Validate local CSV (flexible header aliases & ERVC/EEVC) | Anonymized allowlist summary by default |
| `export_normalized_payroll_csv` | Atomically export verified normalized CSV when `error_count == 0` | Refuses overwrite; anonymized return |
| `inspect_template_headers` | Read header row only of a local blank CSV template | Never reads or returns data/preamble rows |
| `draft_mapping_profile` | Auto-draft a local JSON mapping profile with heuristic suggestions | Header-only; human verification required |
| `validate_mapping_profile` | Verify a local JSON mapping profile against a blank template | Reads no payroll rows |
| `export_mapped_template_csv` | Validate + map payroll CSV into your template layout (supports `dry_run`) | Atomic write; refuses overwrite; zero PII/static values returned |

### MCP Resources (`resources/list`, `resources/read`)
All 7 employer guides are also exposed as Markdown MCP resources under `empf://guides/<guide_id>`.

---

## Repository Structure

```text
empf-employer-payroll-mcp/
├── pyproject.toml                        # Zero-dependency package definition
├── SKILL.md                              # AI Agent Skill specification (v0.3.0)
├── README.md                             # English README (default)
├── README.zh-Hant.md                     # Traditional Chinese README (繁體中文)
├── README.zh-Hans.md                     # Simplified Chinese README (简体中文)
├── mcp_config.example.json               # MCP client configuration example
├── empf_payroll/                         # Core zero-dependency Python 3.9+ package
│   ├── models.py                         # Domain dataclasses
│   ├── rules.py                          # HK MPF statutory rules & 30-day holiday engine
│   ├── knowledge.py                      # Offline HK Employer & HR MPF Knowledge Base
│   ├── privacy.py                        # Allowlist anonymizer, formula-injection check, atomic writes
│   ├── validator.py                      # Flexible header-alias CSV validator & normalizer
│   ├── mapper.py                         # Header-only inspector, profile drafter & template mapper
│   ├── adapters.py                       # Local Bulk Upload preparation adapter
│   ├── cli.py                            # Unified CLI (`python3 -m empf_payroll`)
│   └── mcp_server.py                     # Zero-dependency JSON-RPC 2.0 stdio MCP server
├── scripts/                              # Backward-compatible CLI/MCP wrapper scripts
├── references/                           # Public MPFA/eMPF rule & portal reference notes
├── examples/                             # 100% fictional fixtures (NOT official eMPF templates)
└── tests/                                # Comprehensive offline unittest suite
```

---

## Privacy & Compliance Commitment

- **No employee database**: all payroll CSVs and real mapping profiles stay strictly on your local disk (`.gitignore` blocks `*.xlsx`, `*.xlsm`, `*.local.csv`, `*.local.json`, `profiles/private/`, `templates/private/`, `data/`, `output/`).
- **Human-in-the-loop**: every final upload, remittance statement submission, enrolment/termination, and payment must be reviewed and confirmed manually inside `portal.empf.org.hk`.

## License

[MIT License](./LICENSE)
