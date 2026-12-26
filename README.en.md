# eMPF Employer MCP (`empf-employer-mcp`)

[繁體中文](./README.md) | **English** | [简体中文](./README.zh-Hans.md)

[![Tests](https://github.com/solver-peterson/empf-employer-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/solver-peterson/empf-employer-mcp/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-brightgreen.svg)](#quick-start)

An open-source, **local-first, privacy-preserving** Hong Kong MPF **full employer lifecycle** toolkit and zero-dependency MCP Server — covering **New-Hire Enrolment**, **Statutory Contributions (5 official regimes)**, **Employee Termination & 1 May 2025 Offsetting Checks**, **Bulk Upload CSV Template Mapping**, **Source-Pinned Offline Employer Knowledge Base**, and **Automated Regulatory Watch**.

> **Honest Scope & Disclaimer**: Independent, unofficial open-source project — **not** affiliated with or endorsed by MPFA, the Labour Department, or eMPF Platform Company Limited. Runs **100% locally** with **zero employee PII database**. It does **not** connect to any eMPF API, does **not** reverse-engineer private `portal.empf.org.hk` endpoints, and does **not** bypass iAM Smart (智方便) or OTP. All statutory calculations and knowledge guides are reference aids pinned to official public URLs — verify final submissions manually on `portal.empf.org.hk` or with your CPA.

---

## Three Ways to Connect (Choose by Your Workflow)

| Mode | Best For | Convenience, Privacy & Updates |
|---|---|---|
| **Mode A: One-URL Remote MCP (Streamable HTTP)** | Bosses & HR asking MPF rules, calculations, deadlines, and manual portal entry steps with zero install | **Zero setup!** Paste one URL; maintainer controls instant regulatory updates. **Strictly exposes ONLY the 7 Zero-PII tools + 12 public guides** (local CSV tools are hard-blocked for PDPO).<br>• Live online calculator: [`https://empf.mywealth.work/`](https://empf.mywealth.work/)<br>• Public Remote MCP endpoint: `https://empf.mywealth.work/mcp/employer` (direct Hong Kong Cloud Run mirror: `https://empf-employer-mcp-910834253091.asia-east2.run.app/mcp/employer`)<br>• Self-host via [`Dockerfile`](./Dockerfile) on Google Cloud Run, [`api/mcp.py`](./api/mcp.py) on Vercel, or locally via `python3 -m empf_employer serve-http` (headless JSON API; optionally set `EMPF_WEB_DIR` to serve your own static assets). |
| **Mode B: Local `uvx` MCP (Recommended for CSV Payroll Checks)** | HR/accounting teams validating local payroll CSVs & mapping official templates | No `git clone` needed — use [`mcp_config.uvx.example.json`](./mcp_config.uvx.example.json) (`uvx empf-employer-mcp@latest mcp`) to auto-pull the latest PyPI release while keeping all employee data **100% local** (includes offline 180-day statutory staleness warning). |
| **Mode C: Local `git clone` MCP** | Developers or air-gapped environments | Paste the prompt below into your AI tool to auto-clone and configure [`mcp_config.example.json`](./mcp_config.example.json). |

---

## One-Click AI Setup & Ready-to-Use Prompts (No Coding Required)

### Step 1: Paste this prompt into your AI assistant (Claude Code / Cursor / Codex / OpenCode / Antigravity)

```text
Please install and configure the open-source Hong Kong MPF toolkit https://github.com/solver-peterson/empf-employer-mcp locally for me:
1. Clone the repository to my local machine (requires only Python 3.9+, zero third-party dependencies).
2. Run `python3 -m unittest discover -s tests -p 'test_*.py'` to verify everything passes.
3. Add the local MCP server (`python3 <repo_path>/scripts/mcp_server.py`) to my AI client's MCP configuration and tell me if I need to restart the app.
4. Remind me to keep all real employee payroll CSVs strictly local and never paste employee names, HKIDs, or individual salaries into chat.
```

### Step 2: Copy-paste everyday prompts for Bosses & HR

- **New-hire enrolment & 30-day holiday**:
  > "We hired a new employee on 2026-01-16. What is the 60-day MPF enrolment deadline, and do we deduct employee MPF for 2026-02?"
- **Multi-regime MPF calculator**:
  > "Use `calculate_mpf` to calculate: (1) monthly regular staff earning HK$20,000 hired 2026-01-16 for period 2026-02, (2) self-employed person earning HK$400,000/year, and (3) catering Industry Scheme casual worker earning HK$5,000 across 5 working days."
- **Local payroll CSV validation (zero PII sent to AI)**:
  > "Validate my local payroll file `~/Desktop/2026-12_payroll.csv` for period `2026-12` in anonymized summary mode. Show me the totals, due date, and any row error codes without printing employee IDs or individual salaries."
- **Termination & 1 May 2025 offsetting check**:
  > "An employee hired on 2022-01-01 is leaving on 2026-12-20. When must we report termination to eMPF, are payment in lieu of notice and severance excluded from Relevant Income, and how does the 1 May 2025 offsetting abolition apply?"
- **Map your blank official eMPF template locally**:
  > "Inspect ONLY the header row of my blank CSV template at `~/Documents/mpf/blank.csv` and draft a local mapping profile at `~/Documents/mpf/profile.local.json`."

---

## Supported Schemes & Explicit Exclusions (Support Matrix)

By **30 April 2026**, all **12 Hong Kong MPF trustees** completed phased onboarding onto the central eMPF Platform (HSBC, Hang Seng, Manulife, AIA, Sun Life, BOCI-Prudential, BCT / former Principal, BEA, Fidelity, Haitong, etc.). Applicability therefore depends on **scheme & employee category**, not trustee brand:

| Category | Supported? | Regime / Scope |
|---|---|---|
| **Master Trust Schemes — Regular Monthly Employees** (full-time & part-time) | ✅ **Supported** | `regular_monthly` (`$7,100` / `$30,000` / `5%` / `$1,500` cap, 60-day enrolment, 30-day holiday, Bulk Upload CSV validator & mapper) |
| **Master Trust Schemes — Regular Non-Monthly Employees** (weekly / bi-weekly / daily) | ✅ **Supported** | `regular_non_monthly` (`$280` / `$1,000` × wage period days, `5%`) |
| **Self-Employed Persons** (Sole Proprietors / Partners) | ✅ **Supported** | `self_employed_monthly` & `self_employed_yearly` (`$85,200` / `$360,000` / `$18,000` cap) |
| **Industry Schemes — Catering & Construction Casual Employees** (BCT / BEA Industry Schemes) | ✅ **Calculator & Guides Supported** | `casual_industry` (official MPFA 9-band daily scale `$10`–`$50`, non-daily working-day averaging, Day-1 coverage with NO 30-day holiday) |
| **ORSO Schemes (職業退休計劃)** | ❌ **Explicitly NOT Supported** | Governed by a separate ordinance outside eMPF; automatically flagged as unsupported |
| **Automated Portal Login / Submission / Payment** | ❌ **Not Included by Design** | Final upload, enrolment, termination, and payment must be confirmed manually on `portal.empf.org.hk` |

---

## Full Employer MPF Lifecycle Covered (`v0.7.0`)

1. **New-Hire Enrolment (`check_new_hire_enrolment`)**
   - Eligibility & exemption routing (age 18–64, `<60` calendar days, domestic helpers, **overseas visa ≤13 months / overseas retirement scheme**, Industry Scheme Day-1 casual rule, explicit ORSO block).
   - 60-day statutory enrolment deadline countdown (`on_track` / `due_soon` / `overdue`), **60-day first-contribution grace due date** (10th of the month after the calendar month containing day 60, shifted over weekends & HK public holidays), and calendar-month 30-day contribution holiday calculation.
2. **Statutory Calculation & Real-World HR Scenarios (`calculate_mpf`)**
   - Exact `Decimal` (`ROUND_HALF_UP`) math across all **5 official HK MPF regimes**, returning `statutory_basis_as_of`, due date shifted over gazetted **2025–2027 Hong Kong public holidays**, and exact `mpfa.org.hk` / Cap. 485 URLs.
   - Supports **Relevant Income item breakdown** (6 included items vs. 3 excluded items: PILN, SP, LSP), **Voluntary Contributions (`ERVC`/`EEVC` fixed or uncapped % with 15% profits-tax cap flag)**, and **5% statutory late-payment surcharge** (strictly on mandatory contributions only, excluding voluntary).
   - All **13 local tools** expose MCP `outputSchema` and `structuredContent` (`2025-06-18` compliant while staying backward compatible).
3. **Manual eMPF Portal Entry Guide (`get_portal_entry_guide` / `portal-guide` CLI)**
   - Built for Hong Kong SMEs (~1–15 staff): maps calculated outputs directly to verified public `empf.org.hk` Employer User Guide paths (`Manage Contributions > View Contribution Period / Submit Contribution Data > Unsettled Contributions`, `Manage Employee > Enrol New Employees`, `Manage Employee > Terminate Employees`), with explicit blank-field warnings for the 30-day holiday (`EEMC` leave blank, do NOT enter `0`).
4. **Local Payroll Validation & Bulk Upload CSV Mapping**
   - Flexible Hong Kong HR header aliases (`Staff No`, `Relevant Income (HKD)`, `ERMC`, `EEMC`, `ERVC`, `EEVC`, `Date of Employment`, `Last Working Day`), real calendar dates, cross-field checks, CSV formula warnings, header-only blank template inspection, profile drafting, dry-run preview, atomic writes, and **strict allowlist anonymization (zero PII to cloud AI)**.
5. **Employee Termination & 1 May 2025 Offsetting (`check_employee_termination`)**
   - Reporting deadline (10th of next month for regular staff; `<60` days regular staff flagged `under_60_days_exempt`; Industry Scheme casual staff stay Day-1 with no reporting required), final pay Relevant Income exclusions (PILN, SP, LSP), Labour Dept official **EasyCal (計得掂)** & Offsetting Subsidy links (never replacing the official calculator), and **1 May 2025 Abolition of MPF Offsetting** transition classification (`pre_transition_only` / `split_pre_and_post_transition` / `post_transition_only_no_ermc_offset`).
6. **Source-Pinned Offline Employer Knowledge Base (12 Guides + Custom Local Dir)**
   - Searchable in English, Traditional Chinese, Simplified Chinese, and everyday Cantonese terms (`幾時要供`, `董事袍金`, `臨時工`, `取消對沖`, `代通知金`).
   - Supports loading optional private organization guides from `EMPF_EXTRA_KNOWLEDGE_DIR` (gitignored).
7. **Long-Term Automated Regulatory Watch (`.github/workflows/regulatory-watch.yml`)**
   - Runs monthly on GitHub Actions to verify official MPFA, Labour Department, and Hong Kong e-Legislation (Cap. 485 & Cap. 57) URLs in [references/regulatory_watchlist.json](./references/regulatory_watchlist.json). **Never auto-edits legal rules** — opens a `regulatory-review` GitHub Issue whenever statutory markers drift or exceed 90 days since verification.

---

## Quick Start

Requires only **Python 3.9+** with **zero third-party dependencies**:

```bash
# 1. Check new-hire 60-day enrolment deadline & 30-day holiday
python3 -m empf_employer enrol-check --start-date 2026-01-16 --as-of-date 2026-03-10 --period 2026-02

# 2. Calculate across all 5 statutory regimes
python3 -m empf_employer calc --income 20000 --start-date 2026-01-16 --period 2026-02
python3 -m empf_employer calc --income 400000 --regime self_employed_yearly
python3 -m empf_employer calc --income 5000 --regime casual_industry --working-days 5
python3 -m empf_employer calc --income 9000 --regime regular_non_monthly --wage-period-days 7

# 3. Check employee termination deadline & 1 May 2025 offsetting transition
python3 -m empf_employer termination-check --start-date 2022-01-01 --termination-date 2026-12-20

# 4. Ask the source-pinned offline Employer Knowledge Base
python3 -m empf_employer ask "老闆 董事袍金 自僱"
python3 -m empf_employer guides --id supported-schemes-and-scope

# 5. Validate local payroll CSV & map into a blank CSV template (anonymized output)
python3 -m empf_employer validate --input examples/sample_payroll_aliases.csv --period 2026-12
python3 -m empf_employer map \
  --input examples/sample_payroll_aliases.csv \
  --profile examples/sample_mapping_profile.json \
  --template examples/sample_target_template.csv \
  --period 2026-12 \
  --dry-run

# 6. Start the zero-dependency JSON-RPC 2.0 stdio MCP server (13 local tools + 12 resources)
python3 -m empf_employer.mcp_server

# 7. Run all offline unit tests & watchlist audit
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 scripts/regulatory_watch.py --offline-audit
```

---

## MCP Capabilities Exposed (`v0.7.0`)

Configure in Claude Desktop, Cursor, OpenCode, Codex, or Antigravity using [mcp_config.example.json](./mcp_config.example.json) (the remote HTTP endpoint exposes only the 7 stateless Zero-PII tools):

| MCP Tool | Lifecycle Stage | Remote HTTP | Privacy Guarantee |
|---|---|---|---|
| `check_new_hire_enrolment` | Enrolment (60-day deadline, age/overseas 13-month exemptions, regime router) | ✅ | Stateless |
| `calculate_mpf` | Contributions (5 regimes, income breakdown, ERVC/EEVC, 2025–2027 HK holidays, 5% surcharge) | ✅ | Stateless |
| `check_employee_termination` | Termination (deadline, `<60`-day exemption, 2025-05-01 offsetting, EasyCal links) | ✅ | Stateless |
| `get_portal_entry_guide` | Manual eMPF portal entry mapping (paths, blank `EEMC` alert, `structuredContent`) | ✅ | Stateless |
| `validate_payroll_csv` | Monthly Bulk Upload validation (aliases, ERVC/EEVC, dates) | Local only | Allowlist anonymized by default |
| `export_normalized_payroll_csv` | Verified intermediate CSV export | Local only | Atomic write; refuses overwrite; anonymized |
| `inspect_template_headers` | Blank CSV template header detection | Local only | Zero data/preamble rows read |
| `draft_mapping_profile` | Auto-draft `.local.json` mapping profile | Local only | Header-only; human verification required |
| `validate_mapping_profile` | Profile vs. template verification | Local only | Reads no payroll rows |
| `export_mapped_template_csv` | Mapped template CSV export (`dry_run` supported) | Local only | Atomic write; zero PII/static values returned |
| `list_employer_guides` / `get_employer_guide` / `search_employer_knowledge` | Offline Employer/HR Knowledge Base (12 guides + `EMPF_EXTRA_KNOWLEDGE_DIR`) | ✅ | Offline, source-pinned |

All guides are also exposed as standard MCP Resources (`resources/list`, `resources/read` under `empf://guides/<guide_id>`).

## License

[MIT License](./LICENSE)
