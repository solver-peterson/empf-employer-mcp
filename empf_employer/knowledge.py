"""Offline, source-pinned Hong Kong Employer & HR MPF / eMPF Knowledge Base (v0.4.0).

All statutory explanations are grounded strictly in verified public MPFA (`mpfa.org.hk`),
Labour Department (`labour.gov.hk` / `op.labour.gov.hk`), Hong Kong e-Legislation
(`elegislation.gov.hk` Cap. 485 & Cap. 57), and eMPF (`empf.org.hk`) pages.

Supports optional local company-specific markdown guides via `EMPF_EXTRA_KNOWLEDGE_DIR`
(keep private HR policies strictly outside public Git repositories).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .rules import (
    STATUTORY_BASIS_AS_OF,
    URL_CAP57,
    URL_CAP485,
    URL_LABOUR_ABOLITION,
    URL_MPFA_EMPLOYEES,
    URL_MPFA_EMPLOYER_FAQ,
    URL_MPFA_INDUSTRY,
    URL_MPFA_OFFSETTING,
    URL_MPFA_SEP,
    get_staleness_warning,
)

URL_EMPF_BULK = "https://www.empf.org.hk/system-integration/hrsystem_payroll_integration?language_id=1"
URL_EMPF_PORTAL = "https://portal.empf.org.hk/"
URL_MPFA_IV12 = "https://www.mpfa.org.hk/en/-/media/files/information-centre/legislation-and-regulations/guidelines/current-version/part-iv/iv-12/iv_12.pdf"
URL_LABOUR_AOA = "https://www.labour.gov.hk/eng/news/aoa.htm"


@dataclass(frozen=True)
class KnowledgeGuide:
    """One structured, source-pinned offline guide exposed via MCP tools, MCP resources, and CLI."""

    guide_id: str
    title_en: str
    title_zh_hant: str
    summary: str
    keywords: Tuple[str, ...]
    sources: Tuple[str, ...]
    last_verified: str
    statutory_basis: str
    content_md: str

    @property
    def uri(self) -> str:
        return f"empf://guides/{self.guide_id}"


GUIDES: Tuple[KnowledgeGuide, ...] = (
    KnowledgeGuide(
        guide_id="supported-schemes-and-scope",
        title_en="Supported MPF Schemes, Trustees & Explicit Exclusions (Support Matrix)",
        title_zh_hant="支援之強積金受託人、計劃類別及明確不支援清單",
        summary=(
            "All 12 Hong Kong MPF trustees completed onboarding onto eMPF by 30 April 2026. "
            "Clarifies what this toolkit supports (Master Trust regular staff, Self-Employed, "
            "Industry Scheme casual scale) vs. what is explicitly NOT supported (ORSO, auto-login)."
        ),
        keywords=(
            "supported",
            "trustee",
            "scheme",
            "master trust",
            "industry scheme",
            "orso",
            "hsbc",
            "manulife",
            "aia",
            "sun life",
            "bct",
            "bea",
            "boc",
            "hang seng",
            "fidelity",
            "支援",
            "邊間公司",
            "受託人",
            "集成信託",
            "行業計劃",
            "職業退休計劃",
            "不支援",
            "支持哪些",
        ),
        sources=(URL_EMPF_BULK, URL_MPFA_INDUSTRY, URL_MPFA_EMPLOYEES),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="eMPF Phased Onboarding (completed 30 Apr 2026) / Cap. 485",
        content_md="""# Supported MPF Schemes & Explicit Exclusions (支援與不支援清單)

## 1. All 12 Hong Kong MPF Trustees Onboarded to eMPF
By **30 April 2026**, all **12 Hong Kong MPF trustees** completed phased onboarding onto the central eMPF Platform (including HSBC, Hang Seng, Manulife, AIA, Sun Life, BOCI-Prudential, BCT / former Principal, BEA, Fidelity, Haitong, etc.). Employers under any onboarded Master Trust Scheme use the unified eMPF Bulk Upload process.

## 2. Support Matrix
| Category | Supported? | Calculation Regime / Notes |
|---|---|---|
| **Master Trust Schemes — Regular Employees (Monthly)** | **YES** | `regular_monthly` (`$7,100` / `$30,000` / `5%` / `$1,500` cap, 30-day holiday) |
| **Master Trust Schemes — Regular Employees (Non-Monthly)** | **YES** | `regular_non_monthly` (`$280` / `$1,000` × wage period days, `5%`) |
| **Self-Employed Persons (Sole Proprietors / Partners)** | **YES** | `self_employed_monthly` or `self_employed_yearly` (`$85,200` / `$360,000` / `$18,000` cap) |
| **Industry Schemes — Catering & Construction Casual Employees** | **YES (Calculator & Guides)** | `casual_industry` (MPFA official 9-band daily scale `$10`–`$50`, NO 30-day holiday; use Industry Scheme Bulk Upload template) |
| **ORSO Schemes (職業退休計劃)** | **NO (Unsupported)** | Separate statutory regime outside eMPF; consult your ORSO administrator directly |
| **Automated portal login / iAM Smart / payment** | **NO (By Design)** | Final upload & payment must always be confirmed manually on `portal.empf.org.hk` |
""",
    ),
    KnowledgeGuide(
        guide_id="who-must-contribute",
        title_en="Who Must Join & Contribute vs. Who Is Exempt (Age 18–64, 60-Day Rule, Part-Time, Casual)",
        title_zh_hant="誰須參加及供款／誰獲豁免（18–64歲、60日規則、兼職、家傭、臨時僱員）",
        summary=(
            "Explains when an employer MUST enrol and contribute for an employee and when "
            "an employee is exempt (under 18, 65+, <60 days regular employment, domestic helpers, "
            "part-time >=60 days, and construction/catering casual employees)."
        ),
        keywords=(
            "who must contribute",
            "exempt",
            "exemption",
            "18",
            "64",
            "65",
            "60 days",
            "60-day",
            "regular employee",
            "part-time",
            "casual employee",
            "domestic helper",
            "幾時要供",
            "幾時唔使供",
            "唔使供",
            "豁免",
            "年齡",
            "18歲",
            "65歲",
            "60日",
            "兼職",
            "炒散",
            "臨時僱員",
            "臨時工",
            "家傭",
            "外傭",
            "什么时候要供",
            "不用供",
        ),
        sources=(URL_MPFA_EMPLOYER_FAQ, URL_MPFA_EMPLOYEES, URL_CAP485),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="MPFSO Cap. 485",
        content_md="""# Who Must Join & Contribute vs. Who Is Exempt (誰須供款／誰獲豁免)

## 1. Regular Employees (一般僱員 — 全職及兼職皆適用)
- **Age 18 to 64** employed continuously for **60 calendar days or more** (full-time **or part-time**):
  - Employer **MUST enrol** within the first **60 calendar days** (`start_date + 59 days`).
  - Employer mandatory contribution (`ERMC`) applies from **Day 1**; employee (`EEMC`) has the 30-day contribution holiday.
- **Employed for less than 60 calendar days** (non-casual regular employee):
  - Generally NOT required to join MPF.
  - *Important*: Count **calendar days of employment**, NOT working days/hours (a part-time employee working 1 day/week under a 60+ calendar-day contract MUST be enrolled!).

## 2. Common Exempt Persons (常見豁免人士)
- **Under age 18** or **aged 65 or above**.
- **Domestic employees** (家庭傭工／外傭 in private households).
- **Self-employed licensed hawkers** (持牌小販).
- **Persons covered by statutory pension/provident funds** or **MPF-exempted ORSO schemes**.
- **Overseas persons** entering Hong Kong for employment for **not more than 13 months**, or already covered by an overseas retirement scheme.

## 3. Casual Employees in Catering & Construction (飲食及建造業臨時僱員)
- Aged 18–64 hired day-to-day or for a fixed period **under 60 days** in catering or construction:
  - **Even for 1 single day**, coverage is mandatory from Day 1 with **NO 30-day holiday** (see `non-monthly-and-casual-schemes`).
""",
    ),
    KnowledgeGuide(
        guide_id="directors-and-self-employed",
        title_en="Bosses, Sole Proprietors, Partners & Company Directors (Director's Fees & Annual SEP Caps)",
        title_zh_hant="老闆自僱（獨資／合夥人）vs 有限公司董事、董事袍金與雙重身分",
        summary=(
            "Clarifies MPF rules for business owners: sole proprietors/partners are Self-Employed Persons "
            "($85,200/$360,000/$18,000 yearly caps), executive directors are regular employees, "
            "and non-executive directors receiving office-holder fees only are generally exempt."
        ),
        keywords=(
            "boss",
            "owner",
            "director",
            "executive director",
            "non-executive director",
            "director's fee",
            "directors fee",
            "self-employed",
            "sep",
            "sole proprietor",
            "partner",
            "85200",
            "360000",
            "18000",
            "dual status",
            "老闆",
            "老細",
            "董事",
            "執行董事",
            "非執行董事",
            "董事袍金",
            "自僱",
            "獨資",
            "合夥人",
            "無限公司",
            "有限公司",
            "一年一次",
            "雙重身分",
            "自雇",
            "董事袍金",
        ),
        sources=(URL_MPFA_SEP, URL_MPFA_EMPLOYER_FAQ, URL_CAP485),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="MPFSO Cap. 485 (SEP & Employee Definitions)",
        content_md="""# Bosses, Self-Employed Persons & Company Directors (老闆、自僱與董事規則)

## 1. Sole Proprietors & Partners (無限公司東主／合夥人 = 自僱人士 SEP)
- Aged 18–64 MUST enrol within **60 days** of becoming self-employed — **even if earnings are below the minimum level**.
- Choose **monthly** or **yearly** contribution cycle (single 5% personal contribution; no separate employer portion):

| Cycle | Exempt Below | 5% Band | Maximum Contribution Cap |
|---|---|---|---|
| **Monthly** | `< $7,100` | `$7,100` – `$30,000` | **`$1,500 / month`** |
| **Yearly** | `< $85,200` | `$85,200` – `$360,000` | **`$18,000 / year`** |

Use `calculate_mpf` with `regime="self_employed_monthly"` or `"self_employed_yearly"`.

## 2. Limited Company Directors (有限公司董事)
MPFA looks at **actual operational role & employment relationship**, NOT merely the label "director's fee":
- **Executive Directors (執行董事)**: Involved in daily operations/management → treated as **regular employees**. Both the company (5% ERMC) and director (5% EEMC) must contribute on remuneration (including fees paid under an employment relationship).
- **Non-Executive Directors (非執行董事)**: Not involved in daily operations, receiving fees solely as an office holder → **NOT covered as employees**; no mandatory MPF required.
- **Dual Status (雙重身分)**: Acting as both a company employee/executive director AND a sole proprietor/partner requires **two separate MPF memberships** calculated independently.

## 3. Annual Lump-Sum Director's Fee — Verification Warning
- If an executive director is on a monthly wage cycle with `$0` in 11 months and one lump-sum payment in 1 month, statutory monthly limits cap that payment month at `$30,000` (`$1,500` each).
- **Professional review required**: Because annual lump-sum director's fees intersect with Employment Ordinance wage-period rules, IRD IR56B reporting, and office-holder vs. employment characterization, **always confirm with your CPA / company secretary or MPFA**.
""",
    ),
    KnowledgeGuide(
        guide_id="income-thresholds",
        title_en="Monthly Relevant Income Thresholds ($7,100 / $30,000 / 5% / $1,500 Cap & Voluntary Contributions)",
        title_zh_hant="月薪有關入息上下限（$7,100 / $30,000 / 5% / $1,500 上限與自願性供款）",
        summary=(
            "Exact monthly mandatory contribution bands for regular employees: below HK$7,100 "
            "(employer still pays 5%, employee pays $0), HK$7,100–$30,000 (5% each), and "
            "above HK$30,000 (capped at HK$1,500 each)."
        ),
        keywords=(
            "relevant income",
            "7100",
            "30000",
            "1500",
            "5%",
            "cap",
            "threshold",
            "ermc",
            "eemc",
            "ervc",
            "eevc",
            "voluntary",
            "有關入息",
            "上下限",
            "低過7100",
            "少過7100",
            "上限",
            "封頂",
            "自願性供款",
            "點計",
            "怎么算",
        ),
        sources=(URL_MPFA_EMPLOYEES, URL_CAP485),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="MPFSO Cap. 485 Schedules 2 & 3",
        content_md="""# Monthly Relevant Income Thresholds (月薪有關入息上下限)

| Monthly Relevant Income (HKD) | Employer Mandatory (ERMC) | Employee Mandatory (EEMC) |
|---|---|---|
| **Less than `$7,100`** | **`5%`** of relevant income | **`$0.00`** (Employee exempt!) |
| **`$7,100` to `$30,000`** (inclusive) | **`5%`** of relevant income | **`5%`** of relevant income |
| **More than `$30,000`** | **`$1,500.00`** (capped) | **`$1,500.00`** (capped) |

- **Common myth**: Staff earning below `$7,100` do NOT exempt the employer — the **employer MUST still pay 5% ERMC**.
- **Voluntary Contributions (ERVC / EEVC)**: Governed by employer scheme rules rather than statutory caps.
""",
    ),
    KnowledgeGuide(
        guide_id="non-monthly-and-casual-schemes",
        title_en="Non-Monthly Pay Cycles ($280/$1,000 per Day) & Industry Scheme Casual Employee Scale ($10–$50)",
        title_zh_hant="非月薪糧期（每日 $280/$1,000）及行業計劃臨時僱員日薪供款級別表（$10–$50）",
        summary=(
            "Exact statutory calculation for weekly/bi-weekly/daily regular staff ($280/$1,000 x days) "
            "AND the official MPFA 9-band daily contribution scale ($10-$50) for catering & construction "
            "Industry Scheme casual employees (including non-daily averaging)."
        ),
        keywords=(
            "non-monthly",
            "weekly",
            "bi-weekly",
            "daily",
            "280",
            "1000",
            "industry scheme",
            "casual",
            "catering",
            "construction",
            "contribution scale",
            "日薪",
            "週薪",
            "雙週薪",
            "非月薪",
            "行業計劃",
            "臨時工",
            "臨時僱員",
            "炒散",
            "飲食",
            "建造",
            "級別表",
            "日薪级別",
        ),
        sources=(URL_MPFA_EMPLOYEES, URL_MPFA_INDUSTRY, URL_CAP485),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="MPFSO Cap. 485 Schedules 2 & 3 / MPFA Industry Schemes Scale",
        content_md="""# Non-Monthly Pay Cycles & Industry Scheme Casual Employees (非月薪與臨時工)

## 1. Non-Monthly Regular Employees (`regime="regular_non_monthly"`)
For weekly, bi-weekly, or daily regular employees (Master Trust):
- **Minimum Relevant Income**: **`$280` × number of days in wage period** (below this: employee pays `$0`, employer still pays `5%`).
- **Maximum Relevant Income**: **`$1,000` × number of days in wage period** (cap: `5%` of max level each).
- *MPFA example (7-day weekly cycle)*: Min = **`$1,960`**, Max = **`$7,000`**, Cap = **`$350.00`** each.

## 2. Industry Scheme Casual Employees — Catering & Construction (`regime="casual_industry"`)
- **NO 30-day contribution holiday**: Both employer and casual employee contribute from **Day 1**.
- Under Industry Schemes (BCT / BEA Industry Scheme), contributions follow MPFA's official **Daily Contribution Scale** (NOT flat 5%):

| Daily Relevant Income (HKD) | Employer Daily | Employee Daily |
|---|---:|---:|
| Less than `$280` | `$10` | `$0` (Not required) |
| `$280` to less than `$350` | `$15` | `$15` |
| `$350` to less than `$450` | `$20` | `$20` |
| `$450` to less than `$550` | `$25` | `$25` |
| `$550` to less than `$650` | `$30` | `$30` |
| `$650` to less than `$750` | `$35` | `$35` |
| `$750` to less than `$850` | `$40` | `$40` |
| `$850` to less than `$950` | `$45` | `$45` |
| `$950` or more (capped at `$1,000` max daily RI) | `$50` | `$50` |

- **Non-daily-rated casual workers**: `Average Daily RI = Period RI ÷ Working Days` → look up daily scale → multiply by `Working Days`.
  - *MPFA official example*: `$5,000` over 5 working days → avg `$1,000/day` → `$50 × 5 = $250` each.
- *Termination note*: Under Industry Schemes, employers do **not** need to notify eMPF of a casual employee's termination.
""",
    ),
    KnowledgeGuide(
        guide_id="relevant-income-inclusions",
        title_en="Relevant Income Checklist: What Is Included vs. Excluded (Bonus, Commission, PILN, SP/LSP)",
        title_zh_hant="有關入息明細清單：計入項目 vs 排除項目（花紅、佣金、津貼、代通知金、遣散費）",
        summary=(
            "Exact MPFA definition of Relevant Income: includes wages, salary, leave pay, fees, "
            "commissions, bonuses, gratuities, perquisites & monetary allowances; excludes "
            "payment in lieu of notice (PILN), severance payment, and long service payment."
        ),
        keywords=(
            "relevant income",
            "bonus",
            "commission",
            "allowance",
            "leave pay",
            "gratuity",
            "payment in lieu of notice",
            "piln",
            "severance",
            "long service payment",
            "花紅",
            "雙糧",
            "佣金",
            "津貼",
            "假期工資",
            "代通知金",
            "遣散費",
            "長期服務金",
            "計唔計",
            "包唔包",
            "有关入息",
        ),
        sources=(URL_MPFA_EMPLOYER_FAQ, URL_MPFA_IV12, URL_CAP485),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="MPFSO Cap. 485 s.2 / MPFA Guideline IV.12",
        content_md="""# Relevant Income Checklist (有關入息計入與排除項目)

## 1. INCLUDED in Relevant Income (須計入有關入息)
Any monetary payment paid or payable by an employer directly or indirectly to an employee in consideration of employment:
- Wages & basic salary (工資及底薪)
- Leave pay / accrued annual leave pay (假期工資／年假薪酬)
- Fees (費用，包括執行董事僱傭性質之袍金)
- Commissions (佣金)
- Bonuses & double pay (花紅、雙糧、獎金)
- Contractual gratuities, perquisites, and monetary allowances (合約酬金、賞錢、現金津貼如交通／膳食津貼)

## 2. EXCLUDED from Relevant Income (不計入有關入息，無須供款)
- **Payment in lieu of notice (代通知金)** — compensation for contract termination, NOT remuneration for services rendered.
- **Statutory Severance Payment (遣散費)** under the Employment Ordinance (Cap. 57).
- **Statutory Long Service Payment (長期服務金)** under the Employment Ordinance (Cap. 57).

*Note*: For unusual non-cash benefits or reimbursements of genuine business expenses, verify against MPFA Guideline IV.12 or your CPA.
""",
    ),
    KnowledgeGuide(
        guide_id="new-hire-60-and-30-days",
        title_en="New Hires: 60-Day Enrolment, 30-Day Employee Holiday & Blank EEMC Rule",
        title_zh_hant="新入職僱員：60日登記期、30日免供期（含首個不完整糧期）及 EEMC 留空規則",
        summary=(
            "How the 60-day enrolment deadline and 30-day employee contribution holiday work, "
            "including MPFA's official 16 January example and eMPF's blank-vs-zero EEMC tip."
        ),
        keywords=(
            "new hire",
            "new employee",
            "enrol",
            "enrolment",
            "60 days",
            "30 days",
            "contribution holiday",
            "incomplete payroll period",
            "blank eemc",
            "status N",
            "新員工",
            "新入職",
            "免供期",
            "30日",
            "60日",
            "登記",
            "首個不完整糧期",
            "唔使扣",
            "留空",
            "填0",
            "新员工",
        ),
        sources=(URL_MPFA_EMPLOYEES, URL_MPFA_EMPLOYER_FAQ, URL_EMPF_BULK),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="MPFSO Cap. 485 / eMPF Bulk Upload Guidance",
        content_md="""# New Hires: 60-Day Enrolment & 30-Day Contribution Holiday (新入職僱員規則)

## 1. Two Different Timelines (不要混淆「60日」與「30日」)
1. **60-Day Enrolment Rule (登記期)**: Employer must enrol a regular employee (aged 18–64) on or before the **60th calendar day** (`start_date + 59 days`).
2. **30-Day Employee Contribution Holiday (僱員免供期)**:
   - **Employer (`ERMC`)**: Pays from **Day 1** of employment (NO employer holiday).
   - **Employee (`EEMC`)**: Exempt for the **first 30 calendar days** AND any **incomplete wage period** immediately following the 30th day (for monthly or shorter wage periods; if the wage period is longer than a month, exempt for the calendar month in which the 30th day falls).

## 2. Official MPFA Calendar-Month Example
- **Date of Employment**: `16 January` (monthly calendar wage cycle)
- **First 30 calendar days**: `16 Jan` – `14 Feb` → Employee exempt.
- **First incomplete wage period**: `15 Feb` – `28 Feb` → Employee ALSO exempt.
- **Employee EEMC starts**: **`1 March`** (first complete calendar month strictly after Day 30).

Use `check_new_hire_enrolment` or `calculate_mpf` (`start_date` + `period`) for exact date calculations.

## 3. eMPF Bulk Upload Tip: Leave EEMC Blank During Contribution Holiday
- Public eMPF webinar guidance advises leaving **`EEMC` blank (`""`) rather than `0`** during an employee's contribution holiday to avoid upload errors. Confirm against your active downloaded template's instruction sheet.
""",
    ),
    KnowledgeGuide(
        guide_id="contribution-day-and-surcharge",
        title_en="Statutory Contribution Day (10th of Next Month), Extensions & 5% Late Surcharge",
        title_zh_hant="法定供款日（翌月10日）、順延規則及 5% 遲交附加費",
        summary=(
            "When monthly MPF contributions are due, how Saturday/public holiday/Typhoon No. 8/"
            "Black Rainstorm extensions work, and the 5% default surcharge."
        ),
        keywords=(
            "contribution day",
            "due date",
            "deadline",
            "10th",
            "saturday",
            "sunday",
            "public holiday",
            "gale",
            "typhoon",
            "black rainstorm",
            "late",
            "surcharge",
            "5%",
            "供款日",
            "幾號交",
            "幾時交",
            "10號",
            "10日",
            "紅日",
            "八號風球",
            "黑雨",
            "順延",
            "遲交",
            "遲供",
            "罰款",
            "附加費",
            "逾期",
        ),
        sources=(URL_MPFA_EMPLOYEES, URL_MPFA_EMPLOYER_FAQ, URL_CAP485),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="MPFSO Cap. 485",
        content_md="""# Statutory Contribution Day & Late Surcharge (法定供款日與遲交罰則)

- **Regular monthly employees**: Due on the **10th day of the following month** (remittance statement + full payment).
- **Automatic extension**: If the 10th falls on a **Saturday**, **public holiday (including Sunday)**, **gale warning day (Typhoon Signal No. 8+)**, or **black rainstorm warning day**, the deadline extends to the next day that is none of those days.
- **Late surcharge**: Default contributions incur a **5% statutory surcharge** (credited to the employee's MPF account), plus potential financial penalties or prosecution.
""",
    ),
    KnowledgeGuide(
        guide_id="abolition-of-mpf-offsetting",
        title_en="Abolition of MPF Offsetting Arrangement (Effective 1 May 2025 Transition Rules)",
        title_zh_hant="取消強積金「對沖」安排（2025年5月1日轉制日及轉制前後對沖規則）",
        summary=(
            "Explains the 1 May 2025 Abolition of MPF Offsetting Arrangement: ERMC cannot offset "
            "post-transition SP/LSP (service from 1 May 2025 onwards), while pre-transition service "
            "is grandfathered and ERVC/service gratuities can still offset."
        ),
        keywords=(
            "offsetting",
            "abolition",
            "1 may 2025",
            "2025-05-01",
            "transition date",
            "pre-transition",
            "post-transition",
            "severance",
            "long service payment",
            "sp",
            "lsp",
            "對沖",
            "取消對沖",
            "轉制日",
            "遣散費",
            "長期服務金",
            "長服金",
            "对冲",
            "取消对冲",
        ),
        sources=(URL_LABOUR_ABOLITION, URL_LABOUR_AOA, URL_MPFA_OFFSETTING, URL_CAP57),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="Employment Ordinance Cap. 57 / Labour Department (eff. 1 May 2025)",
        content_md="""# Abolition of MPF Offsetting Arrangement (取消強積金對沖安排)

Effective **1 May 2025** ("transition date", no retrospective effect):

| Employer Benefit Type | Pre-Transition SP/LSP (Service before 1 May 2025) | Post-Transition SP/LSP (Service from 1 May 2025 onwards) |
|---|---|---|
| **Employer Mandatory Contributions (`ERMC`)** | **CAN** still offset (grandfathered) | **CANNOT** offset |
| **Employer Voluntary Contributions (`ERVC`)** | **CAN** offset | **CAN** still offset |
| **Service-based Contractual Gratuities** | **CAN** offset | **CAN** still offset |

- **Pre-transition portion**: Calculated using monthly wages immediately preceding **1 May 2025** and years of service up to that date.
- **Post-transition portion**: Calculated using last full month's wages immediately preceding termination and years of service from **1 May 2025** onwards.
- Use `check_employee_termination` to deterministically classify whether a terminated employee falls under `pre_transition_only`, `split_pre_and_post_transition`, or `post_transition_only_no_ermc_offset`. Verify exact SP/LSP dollar amounts with the Labour Department calculator (`op.labour.gov.hk`) or your CPA.
""",
    ),
    KnowledgeGuide(
        guide_id="termination-checklist",
        title_en="Employee Termination Checklist (Last Working Day, Reporting Deadline & Final Pay)",
        title_zh_hant="員工離職處理清單（最後受僱日、申報死線、尾糧計算與對沖檢查）",
        summary=(
            "Practical checklist for terminated employees (status T): reporting deadline (10th of "
            "following month for regular staff; not required for Industry Scheme casual staff), "
            "final pay exclusions, and 1 May 2025 offsetting check."
        ),
        keywords=(
            "termination",
            "terminated",
            "resign",
            "last working day",
            "cessation",
            "final pay",
            "status T",
            "離職",
            "辭職",
            "解僱",
            "最後一日",
            "最後受僱日",
            "尾糧",
            "离职",
        ),
        sources=(URL_MPFA_EMPLOYER_FAQ, URL_MPFA_INDUSTRY, URL_LABOUR_ABOLITION, URL_CAP57),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="MPFSO Cap. 485 / Employment Ordinance Cap. 57",
        content_md="""# Employee Termination Checklist (員工離職處理清單)

1. **Confirm exact Last Date of Employment (`termination_date`, `YYYY-MM-DD`)** and run `check_employee_termination`.
2. **Final Relevant Income**: Include final salary, accrued annual leave pay, commissions, and bonuses; **EXCLUDE** payment in lieu of notice (代通知金), statutory severance payment, and long service payment.
3. **Reporting Deadline**:
   - **Regular employees**: Notify eMPF (status `T` on `portal.empf.org.hk` / Bulk Upload) on or before the **10th day of the month following termination**.
   - **Industry Scheme casual employees**: Employers are **not** required to notify eMPF of termination, but must remit all contributions up to the final working day.
4. **Check 1 May 2025 Offsetting Transition**: See `abolition-of-mpf-offsetting`.
""",
    ),
    KnowledgeGuide(
        guide_id="empf-bulk-upload-workflow",
        title_en="Step-by-Step Monthly Workflow for Bosses & HR (Local Tool + eMPF Bulk Upload)",
        title_zh_hant="老闆／HR 每月實戰操作教學（本機檢核 ＋ 範本映射 ＋ 積金易批量上載）",
        summary=(
            "End-to-end practical guide showing how a Hong Kong employer or HR team uses this MCP "
            "each month without ever uploading private employee PII to cloud AI."
        ),
        keywords=(
            "how to use",
            "workflow",
            "step by step",
            "bulk upload",
            "simplified template",
            "standard template",
            "portal",
            "hr",
            "csv",
            "template",
            "點用",
            "怎麼用",
            "教學",
            "步驟",
            "流程",
            "批量上載",
            "簡易範本",
            "標準範本",
            "積金易",
            "怎么用",
            "批量上传",
        ),
        sources=(URL_EMPF_BULK, URL_EMPF_PORTAL),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="eMPF Bulk Upload Templates (v1.5.1 public guidance)",
        content_md="""# Step-by-Step Monthly Workflow for Bosses & HR (僱主／HR 每月操作教學)

## One-Time Setup
1. Log in to `portal.empf.org.hk` and download the latest official **Simplified Template (WITH Built-in Checking)** (or save its blank CSV header row locally).
2. Run `inspect_template_headers` (reads ONLY the header row; zero data rows read) and `draft_mapping_profile` to save a `.local.json` profile outside Git, then verify with `validate_mapping_profile`.

## Monthly Routine
1. **Check new hires & terminations**: Use `check_new_hire_enrolment` (60-day deadlines & 30-day holidays) and `check_employee_termination` (reporting deadlines & 2025-05-01 offsetting).
2. **Validate payroll CSV locally**: Run `validate_payroll_csv` — AI receives ONLY anonymized totals, status counts, due-date notes, and row error codes (zero names/HKIDs/salaries).
3. **Dry-run & export mapped CSV**: Run `export_mapped_template_csv` (`dry_run: true`, then `dry_run: false`). Source files are never overwritten.
4. **Human review & manual upload**: Complete any blank/manual columns locally, verify totals, and submit & pay manually on `portal.empf.org.hk` on or before the 10th of the next month.
""",
    ),
    KnowledgeGuide(
        guide_id="error-codes-and-privacy",
        title_en="Validation Error Codes Handbook & PDPO Privacy Guardrails",
        title_zh_hant="驗證錯誤碼排錯手冊與私隱安全守則（PDPO）",
        summary=(
            "Reference guide to every error and warning code emitted by empf-employer-mcp, plus why "
            "this tool intentionally has NO employee database and never sends PII to cloud AI."
        ),
        keywords=(
            "error code",
            "warning",
            "mismatch",
            "troubleshoot",
            "privacy",
            "pdpo",
            "pii",
            "database",
            "anonymize",
            "formula injection",
            "ER_CONTRIBUTION_MISMATCH",
            "EE_CONTRIBUTION_MISMATCH",
            "NEW_HIRE_HOLIDAY_REVIEW",
            "NEW_HIRE_HOLIDAY_ZERO_EE",
            "TERMINATION_BEFORE_START",
            "POTENTIAL_CSV_FORMULA",
            "錯誤碼",
            "排錯",
            "私隱",
            "個人資料",
            "資料庫",
            "數據庫",
            "匿名",
            "去敏",
            "错误码",
            "隐私",
        ),
        sources=(URL_EMPF_BULK,),
        last_verified=STATUTORY_BASIS_AS_OF,
        statutory_basis="Local Validator Schema & HK PDPO Privacy-by-Design",
        content_md="""# Validation Error Codes Handbook & Privacy Guardrails (錯誤碼排錯與私隱須知)

## 1. Hard Errors (必須修正才可匯出)
- `MISSING_EMPLOYEE_REF` / `DUPLICATE_EMPLOYEE_REF`: Empty or duplicate staff ID.
- `INVALID_STATUS`: Must be `N`, `E`, or `T`.
- `INVALID_RELEVANT_INCOME`: Blank, non-numeric, or negative.
- `INVALID_START_DATE` / `INVALID_TERMINATION_DATE`: Must be a real `YYYY-MM-DD` calendar date.
- `TERMINATION_BEFORE_START`: `termination_date` is earlier than `start_date`.
- `ER_CONTRIBUTION_MISMATCH` / `EE_CONTRIBUTION_MISMATCH`: Declared contribution differs from exact `Decimal` statutory calculation.
- `INVALID_ER_VOLUNTARY` / `INVALID_EE_VOLUNTARY`: Optional voluntary contribution invalid or negative.

## 2. Advisory Warnings (不阻擋匯出，但建議人工覆核)
- `NEW_HIRE_HOLIDAY_REVIEW` / `NEW_HIRE_HOLIDAY_ZERO_EE`: Verify 30-day contribution holiday & blank-EEMC template rule.
- `TERMINATION_DATE_MISSING`, `START_DATE_AFTER_PERIOD`, `TERMINATION_BEFORE_PERIOD`, `POTENTIAL_CSV_FORMULA`.

## 3. Why There Is NO Employee Database
- Stateless by design under Hong Kong **PDPO**: payroll files stay on your own computer; AI only sees allowlisted aggregate totals and error codes (`anonymize_summary=true` by default).
""",
    ),
)

_TOKEN_RE = re.compile(r"[a-z0-9_]+|[\u4e00-\u9fff]+", re.IGNORECASE)


def _parse_local_markdown_guide(md_path: Path) -> Optional[KnowledgeGuide]:
    """Load an optional local private markdown guide from EMPF_EXTRA_KNOWLEDGE_DIR."""
    try:
        text = md_path.read_text(encoding="utf-8")
    except OSError:
        return None
    slug = re.sub(r"[^a-z0-9_-]+", "-", md_path.stem.lower()).strip("-") or "custom-guide"
    guide_id = f"local-{slug}"
    title_en = md_path.stem.replace("-", " ").replace("_", " ").title()
    title_zh = title_en
    summary = f"Local custom guide loaded from {md_path.name}"
    keywords: List[str] = [slug, title_en.lower()]
    last_verified = "local-custom"
    body = text

    # Optional simple key: value frontmatter delimited by ---
    if text.startswith("---\n"):
        parts = text.split("\n---\n", 1)
        if len(parts) == 2:
            fm, body = parts[0][4:], parts[1]
            for line in fm.splitlines():
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                key, val = k.strip().lower(), v.strip()
                if key == "title_en" and val:
                    title_en = val
                elif key == "title_zh_hant" and val:
                    title_zh = val
                elif key == "title" and val:
                    title_en = val
                    title_zh = val
                elif key == "summary" and val:
                    summary = val
                elif key == "keywords" and val:
                    keywords.extend(x.strip() for x in val.split(",") if x.strip())
                elif key == "last_verified" and val:
                    last_verified = val

    return KnowledgeGuide(
        guide_id=guide_id,
        title_en=title_en,
        title_zh_hant=title_zh,
        summary=summary,
        keywords=tuple(dict.fromkeys(keywords)),
        sources=("local-custom-knowledge",),
        last_verified=last_verified,
        statutory_basis="Local Organization Policy (User-Provided)",
        content_md=body.strip(),
    )


def get_all_guides() -> Tuple[KnowledgeGuide, ...]:
    """Return all built-in guides plus any optional local guides from EMPF_EXTRA_KNOWLEDGE_DIR."""
    extra_dir = os.environ.get("EMPF_EXTRA_KNOWLEDGE_DIR", "").strip()
    if not extra_dir:
        return GUIDES
    dir_path = Path(extra_dir).expanduser().resolve()
    if not dir_path.is_dir():
        return GUIDES
    extras: List[KnowledgeGuide] = []
    for md_file in sorted(dir_path.glob("*.md")):
        parsed = _parse_local_markdown_guide(md_file)
        if parsed is not None:
            extras.append(parsed)
    return GUIDES + tuple(extras)


def _extract_query_terms(query: str) -> Tuple[str, List[str]]:
    cleaned = (query or "").strip().lower()
    if not cleaned:
        return "", []
    raw_tokens = _TOKEN_RE.findall(cleaned)
    terms: List[str] = []
    seen = set()
    for tok in raw_tokens:
        if tok not in seen:
            terms.append(tok)
            seen.add(tok)
        if len(tok) >= 2 and all("\u4e00" <= ch <= "\u9fff" for ch in tok):
            for i in range(len(tok) - 1):
                bg = tok[i : i + 2]
                if bg not in seen:
                    terms.append(bg)
                    seen.add(bg)
    return cleaned, terms


_GUIDE_LOCALIZATION: Dict[str, Dict[str, Any]] = {
    "supported-schemes-and-scope": {
        "category": "new_hire",
        "title_zh_hans": "支持的强积金受托人及计划类别总览（全港 12 家受托人）",
        "summary_zh_hant": "全港 12 家強積金受託人已於 2026 年 4 月 30 日前全面接入積金易平台。本工具支援集成信託（月薪及非月薪）、自僱人士及飲食／建造業行業計劃試算。",
        "summary_zh_hans": "全港 12 家强积金受托人已于 2026 年 4 月 30 日前全面接入积金易平台。本工具支持集成信托（月薪及非月薪）、自雇人士及饮食／建造业行业计划试算。",
        "key_points_zh_hant": (
            "支援全港 12 家強積金受託人（如宏利、匯豐、友邦、永明、銀聯等）。",
            "涵蓋集成信託一般僱員（月薪及非月薪，含自願性供款與 5% 遲交附加費計算）。",
            "涵蓋自僱人士（月供／年供）及飲食、建造業行業計劃臨時僱員日薪級別表。",
        ),
        "key_points_zh_hans": (
            "支持全港 12 家强积金受托人（如宏利、汇丰、友邦、永明、银联等）。",
            "涵盖集成信托一般雇员（月薪及非月薪，含自愿性供款与 5% 迟交附加费计算）。",
            "涵盖自雇人士（月供／年供）及饮食、建造业行业计划临时雇员日薪级别表。",
        ),
        "key_points_en": (
            "Supports all 12 MPF trustees onboarded onto eMPF by 30 April 2026.",
            "Covers Master Trust regular staff (monthly/non-monthly, voluntary ERVC/EEVC, and 5% late surcharge).",
            "Covers self-employed persons and catering/construction Industry Scheme casual scales.",
        ),
    },
    "who-must-contribute": {
        "category": "new_hire",
        "title_zh_hans": "谁须参加及供款／谁获豁免（18–64岁、60日规则、兼职、家佣、临时雇员）",
        "summary_zh_hant": "說明僱主在什麼情況下必須為員工登記及供款，以及哪些情況可獲法定豁免（如未滿 18 歲、年滿 65 歲、受僱少於 60 日之一般僱員及家庭傭工）。",
        "summary_zh_hans": "说明雇主在什么情况下必须为员工登记及供款，以及哪些情况可获法定豁免（如未满 18 岁、年满 65 岁、受雇少于 60 日之一般雇员及家庭佣工）。",
        "key_points_zh_hant": (
            "18 至 64 歲且連續受僱滿 60 日之全職或兼職僱員均須登記強積金。",
            "私人住戶家庭傭工、未滿 18 歲或年滿 65 歲人士一般獲法定豁免。",
            "飲食及建造業臨時僱員無 60 日門檻，須由受僱首日起參與供款。",
        ),
        "key_points_zh_hans": (
            "18 至 64 岁且连续受雇满 60 日之全职或兼职雇员均须登记强积金。",
            "私人住户家庭佣工、未满 18 岁或年满 65 岁人士一般获法定豁免。",
            "饮食及建造业临时雇员无 60 日门槛，须由受雇首日起参与供款。",
        ),
        "key_points_en": (
            "Full-time and part-time staff aged 18–64 employed 60+ calendar days must be enrolled.",
            "Private household domestic helpers, under-18s, and 65+ employees are generally exempt.",
            "Catering and construction casual workers require coverage from Day 1 with no 60-day threshold.",
        ),
    },
    "directors-and-self-employed": {
        "category": "special_roles",
        "title_zh_hans": "老板自雇（独资／合伙人）vs 有限公司董事、董事袍金与双重身份",
        "summary_zh_hant": "釐清獨資東主與合夥人（屬自僱人士，年供上限 $18,000）及有限公司董事（領薪執行董事屬一般僱員，僅收袍金之非執行董事一般毋須供款）的分別。",
        "summary_zh_hans": "厘清独资东主与合伙人（属自雇人士，年供上限 $18,000）及有限公司董事（领薪执行董事属一般雇员，仅收袍金之非执行董事一般毋须供款）的区别。",
        "key_points_zh_hant": (
            "獨資東主及合夥人屬自僱人士：即使入息低於下限亦須於 60 日內登記，年上限 $18,000。",
            "有限公司支薪執行董事屬僱員，須按月薪規則計算僱主及僱員各 5%。",
            "只收取董事袍金而無參與公司日常管理之董事，視乎事實安排可能不屬僱員供款範圍。",
        ),
        "key_points_zh_hans": (
            "独资东主及合伙人属自雇人士：即使入息低于下限亦须于 60 日内登记，年上限 $18,000。",
            "有限公司支薪执行董事属雇员，须按月薪规则计算雇主及雇员各 5%。",
            "只收取董事袍金而无参与公司日常管理之董事，视乎事实安排可能不属雇员供款范围。",
        ),
        "key_points_en": (
            "Sole proprietors and partners are self-employed (must enrol within 60 days; $18,000 yearly cap).",
            "Salaried executive directors of limited companies are employees under regular monthly rules.",
            "Non-executive directors receiving fees without day-to-day duties should verify employment status carefully.",
        ),
    },
    "income-thresholds": {
        "category": "monthly_payroll",
        "title_zh_hans": "月薪有关入息上下限（$7,100 / $30,000 / 5% / $1,500 上限与自愿性供款）",
        "summary_zh_hant": "整理一般月薪僱員的法定強制性供款比例與上下限：低於 $7,100 僱主仍須供 5% 而僱員免供；超過 $30,000 時雙方各以 $1,500 封頂。",
        "summary_zh_hans": "整理一般月薪雇员的法定强制性供款比例与上下限：低于 $7,100 雇主仍须供 5% 而雇员免供；超过 $30,000 时双方各以 $1,500 封顶。",
        "key_points_zh_hant": (
            "月薪低於 $7,100：僱主須供 5%，僱員無須供款（$0）。",
            "月薪 $7,100 至 $30,000：僱主與僱員各供有關入息的 5%。",
            "月薪高於 $30,000：僱主與僱員強制性供款各以每月 $1,500 為上限。",
        ),
        "key_points_zh_hans": (
            "月薪低于 $7,100：雇主须供 5%，雇员无须供款（$0）。",
            "月薪 $7,100 至 $30,000：雇主与雇员各供有关入息的 5%。",
            "月薪高于 $30,000：雇主与雇员强制性供款各以每月 $1,500 为上限。",
        ),
        "key_points_en": (
            "Below HK$7,100: employer contributes 5%; employee is exempt ($0).",
            "HK$7,100 to HK$30,000: employer and employee each contribute 5%.",
            "Above HK$30,000: both mandatory contributions cap at HK$1,500/month each.",
        ),
    },
    "non-monthly-and-casual-schemes": {
        "category": "special_roles",
        "title_zh_hans": "非月薪粮期（每日 $280/$1,000）及行业计划临时雇员日薪供款级别表（$10–$50）",
        "summary_zh_hant": "涵蓋週薪、雙週薪及日薪一般僱員按日換算門檻的方法，以及飲食與建造業行業計劃臨時僱員的 9 級官方日薪供款級別表。",
        "summary_zh_hans": "涵盖周薪、双周薪及日薪一般雇员按日换算门槛的方法，以及饮食与建造业行业计划临时雇员的 9 级官方日薪供款级别表。",
        "key_points_zh_hant": (
            "非月薪一般僱員按糧期日數換算：$280/日為下限、$1,000/日為上限。",
            "行業計劃臨時工採用官方 9 級日薪供款表，每日供款介乎 $10 至 $50。",
            "行業計劃臨時僱員並無 30 日免供期，首個工作日起即須計算供款。",
        ),
        "key_points_zh_hans": (
            "非月薪一般雇员按粮期日数换算：$280/日为下限、$1,000/日为上限。",
            "行业计划临时工采用官方 9 级日薪供款表，每日供款介乎 $10 至 $50。",
            "行业计划临时雇员并无 30 日免供期，首个工作日起即须计算供款。",
        ),
        "key_points_en": (
            "Non-monthly regular staff scale thresholds by wage-period days ($280 min / $1,000 max per day).",
            "Industry Scheme casual staff follow the official 9-band daily table ($10–$50).",
            "Industry Scheme casual workers have no 30-day contribution holiday.",
        ),
    },
    "relevant-income-inclusions": {
        "category": "monthly_payroll",
        "title_zh_hans": "有关入息明细清单：计入项目 vs 排除项目（花红、佣金、津贴、代通知金、遣散费）",
        "summary_zh_hant": "清楚區分哪些薪酬項目必須計入「有關入息」，哪些項目依法須剔除（特別是代通知金、法定遣散費及長期服務金）。",
        "summary_zh_hans": "清楚区分哪些薪酬项目必须计入「有关入息」，哪些项目依法须剔除（特别是代通知金、法定遣散费及长期服务金）。",
        "key_points_zh_hant": (
            "應計入：底薪、佣金、花紅、假期薪酬、加班費及常規津貼。",
            "須排除：代通知金、法定遣散費（SP）及法定長期服務金（LSP）。",
            "出尾糧前務必核對薪金單項目，避免將排除款項誤算入強積金。",
        ),
        "key_points_zh_hans": (
            "应计入：底薪、佣金、花红、假期薪酬、加班费及常规津贴。",
            "须排除：代通知金、法定遣散费（SP）及法定长期服务金（LSP）。",
            "发尾粮前务必核对薪金单项目，避免将排除款项误算入强积金。",
        ),
        "key_points_en": (
            "Included: salary, wages, leave pay, commissions, bonuses, and regular allowances.",
            "Excluded: payment in lieu of notice (PILN), statutory SP, and statutory LSP.",
            "Double-check final-pay items before calculating last-month MPF contributions.",
        ),
    },
    "new-hire-60-and-30-days": {
        "category": "new_hire",
        "title_zh_hans": "新入职雇员：60日登记期、30日免供期（含首个不完整粮期）及 EEMC 留空规则",
        "summary_zh_hant": "解構新員工入職後的兩大關鍵日期：60 日法定登記限期與首 30 日（連同首個不完整糧期）僱員免供期，以及在積金易填表時留空 EEMC 的要點。",
        "summary_zh_hans": "解构新员工入职后的两大关键日期：60 日法定登记限期与首 30 日（连同首个不完整粮期）雇员免供期，以及在积金易填表时留空 EEMC 的要点。",
        "key_points_zh_hant": (
            "僱主須於一般僱員受僱首 60 日內完成強積金計劃登記。",
            "僱主須由首日起供款；僱員則享有首 30 日及緊接不完整糧期免供。",
            "在積金易平台遇免供期時，僱員強制性供款（EEMC）欄位應留空，切勿填寫 0。",
        ),
        "key_points_zh_hans": (
            "雇主须于一般雇员受雇首 60 日内完成强积金计划登记。",
            "雇主须由首日起供款；雇员则享有首 30 日及紧接不完整粮期免供。",
            "在积金易平台遇免供期时，雇员强制性供款（EEMC）栏位应留空，切勿填写 0。",
        ),
        "key_points_en": (
            "Enrol regular employees within 60 calendar days of employment start.",
            "Employer contributes from Day 1; employee has a 30-day + incomplete-period holiday.",
            "Leave EEMC blank (do not enter 0) on eMPF during a contribution holiday.",
        ),
    },
    "contribution-day-and-surcharge": {
        "category": "monthly_payroll",
        "title_zh_hans": "法定供款日（翌月10日）、顺延规则及 5% 迟交附加费",
        "summary_zh_hant": "說明每月一般僱員的法定供款日（翌月 10 日）、遇週末或公眾假期順延安排，以及逾期供款須繳交 5% 附加費的規定。",
        "summary_zh_hans": "说明每月一般雇员的法定供款日（翌月 10 日）、遇周末或公众假期顺延安排，以及逾期供款须缴纳 5% 附加费的规定。",
        "key_points_zh_hant": (
            "一般月薪僱員須於供款期翌月第 10 日或之前繳清供款。",
            "如供款日適逢星期六、公眾假期、八號風球或黑色暴雨，將順延至下一個工作日。",
            "逾期未清繳之款項須額外繳付拖欠供款額 5% 作為法定附加費。",
        ),
        "key_points_zh_hans": (
            "一般月薪雇员须于供款期翌月第 10 日或之前缴清供款。",
            "如供款日适逢星期六、公众假期、八号风球或黑色暴雨，将顺延至下一个工作日。",
            "逾期未清缴之款项须额外缴付拖欠供款额 5% 作为法定附加费。",
        ),
        "key_points_en": (
            "Regular monthly contributions are due on or before the 10th day of the following month.",
            "If the due date falls on a Saturday, public holiday, T8, or black rainstorm, it shifts to the next working day.",
            "Late contributions incur a statutory 5% surcharge on the outstanding amount.",
        ),
    },
    "abolition-of-mpf-offsetting": {
        "category": "termination",
        "title_zh_hans": "取消强积金「对冲」安排（2025年5月1日转制日及转制前后对冲规则）",
        "summary_zh_hant": "簡明說明 2025 年 5 月 1 日生效的取消強積金對沖安排，助僱主快速分清轉制前後年資對遣散費及長期服務金的影響。",
        "summary_zh_hans": "简明说明 2025 年 5 月 1 日生效的取消强积金对冲安排，助雇主快速分清转制前后年资对遣散费及长期服务金的影响。",
        "key_points_zh_hant": (
            "轉制前（2025-04-30 或之前）累積的僱主強制性供款仍可對沖對應年資。",
            "轉制後（2025-05-01 起）之僱主強制性供款不可用於對沖遣散費或長服金。",
            "僱主自願性供款（ERVC）及按服務年資發放的酬金仍可用作對沖。",
        ),
        "key_points_zh_hans": (
            "转制前（2025-04-30 或之前）累积的雇主强制性供款仍可对冲对应年资。",
            "转制后（2025-05-01 起）之雇主强制性供款不可用于对冲遣散费或长服金。",
            "雇主自愿性供款（ERVC）及按服务年资发放的酬金仍可用作对冲。",
        ),
        "key_points_en": (
            "Pre-transition service (up to 30 April 2025) remains eligible for ERMC offsetting.",
            "From 1 May 2025 onwards, ERMC cannot offset SP or LSP.",
            "Employer voluntary contributions (ERVC) and service-based gratuities remain eligible.",
        ),
    },
    "termination-checklist": {
        "category": "termination",
        "title_zh_hans": "员工离职处理清单（最后受雇日、申报死线、尾粮计算与对冲检查）",
        "summary_zh_hant": "逐步列出員工離職時的強積金處理事項：翌月 10 日前通知積金易、剔除不計入項目，並核對是否受取消對沖轉制影響。",
        "summary_zh_hans": "逐步列出员工离职时的强积金处理事项：翌月 10 日前通知积金易、剔除不计入项目，并核对是否受取消对冲转制影响。",
        "key_points_zh_hant": (
            "一般僱員離職須於翌月 10 日前於「管理僱員 › 終止僱員受僱」申報。",
            "行業計劃臨時僱員無須向積金易提交離職通知，只需清付最後供款。",
            "如須支付遣散費或長服金，建議用勞工處官方計算機覆核分段金額。",
        ),
        "key_points_zh_hans": (
            "一般雇员离职须于翌月 10 日前于「管理雇员 › 终止雇员受雇」申报。",
            "行业计划临时雇员无须向积金易提交离职通知，只需清付最后供款。",
            "如须支付遣散费或长服金，建议用劳工处官方计算机复核分段金额。",
        ),
        "key_points_en": (
            "Report regular staff termination by the 10th of the next month under Manage Employee > Terminate Employees.",
            "Industry Scheme casual workers do not require termination notice on eMPF.",
            "Verify pre-/post-transition SP/LSP amounts via the Labour Department calculator.",
        ),
    },
    "empf-bulk-upload-workflow": {
        "category": "monthly_payroll",
        "title_zh_hans": "老板／HR 每月实战操作教学（本地核对 ＋ 模板映射 ＋ 积金易批量上传）",
        "summary_zh_hant": "為員工人數較多的中小企整理的每月操作步驟：先在自己電腦核對薪資表金額，再上載至積金易平台覆核付款，全程無須外傳員工資料。",
        "summary_zh_hans": "为员工人数较多的中小企整理的每月操作步骤：先在自己电脑核对薪资表金额，再上传至积金易平台复核付款，全程无须外传员工资料。",
        "key_points_zh_hant": (
            "員工 1–15 人可直接用本頁填表對照逐項輸入；人數較多可搭配批量範本。",
            "所有真實姓名、身分證號碼及薪資表均只保留於公司電腦，切勿上載至公開網站。",
            "提交後於積金易核對帳單編號並由獲授權人員親自確認付款。",
        ),
        "key_points_zh_hans": (
            "员工 1–15 人可直接用本页填表对照逐项输入；人数较多可搭配批量模板。",
            "所有真实姓名、身份证号码及薪资表均只保留于公司电脑，切勿上传至公开网站。",
            "提交后于积金易核对账单编号并由获授权人员亲自确认付款。",
        ),
        "key_points_en": (
            "SMEs with 1–15 staff can use the manual portal companion; larger teams can use bulk templates locally.",
            "Keep names, HKIDs, and payroll sheets strictly on your company computer.",
            "Confirm bills and authorise payment manually inside eMPF.",
        ),
    },
    "error-codes-and-privacy": {
        "category": "developer",
        "title_zh_hans": "验证错误码排错手册与隐私安全守则（PDPO）",
        "summary_zh_hant": "供使用本機薪資表檢核功能的技術人員或 HR 參考，說明各錯誤代碼含義及個人資料私隱守則。",
        "summary_zh_hans": "供使用本地薪资表校验功能的技术人员或 HR 参考，说明各错误代码含义及个人资料隐私守则。",
        "key_points_zh_hant": (
            "本指南主要供進階用戶查閱本機 CSV 檢核訊息代碼。",
            "請勿於對話框或公開網頁輸入員工姓名、香港身分證號碼或銀行帳戶。",
            "如發現法定上限或日期異常，應以積金局及積金易官方公告為準。",
        ),
        "key_points_zh_hans": (
            "本指南主要供进阶用户查阅本地 CSV 校验消息代码。",
            "请勿于对话框或公开网页输入员工姓名、香港身份证号码或银行账户。",
            "如发现法定上限或日期异常，应以积金局及积金易官方公告为准。",
        ),
        "key_points_en": (
            "Reference lookup for local CSV validation codes and severity levels.",
            "Never enter employee names, HKIDs, or bank account numbers in public sites or chats.",
            "Always cross-check anomalies against official MPFA and eMPF notices.",
        ),
    },
}


def _localize_guide_meta(g: KnowledgeGuide) -> Dict[str, Any]:
    loc = _GUIDE_LOCALIZATION.get(g.guide_id, {})
    return {
        "category": loc.get("category", "general"),
        "title_zh_hans": loc.get("title_zh_hans", g.title_zh_hant),
        "summary_zh_hant": loc.get("summary_zh_hant", g.summary),
        "summary_zh_hans": loc.get("summary_zh_hans", loc.get("summary_zh_hant", g.summary)),
        "key_points_zh_hant": list(loc.get("key_points_zh_hant", ())),
        "key_points_zh_hans": list(loc.get("key_points_zh_hans", loc.get("key_points_zh_hant", ()))),
        "key_points_en": list(loc.get("key_points_en", ())),
    }


def list_employer_guides() -> List[Dict[str, Any]]:
    """Return metadata for all offline employer/HR MPF guides."""
    return [
        {
            "guide_id": g.guide_id,
            "uri": g.uri,
            "title_en": g.title_en,
            "title_zh_hant": g.title_zh_hant,
            "summary": g.summary,
            **_localize_guide_meta(g),
            "last_verified": g.last_verified,
            "statutory_basis": g.statutory_basis,
            "sources": list(g.sources),
        }
        for g in get_all_guides()
    ]


def get_employer_guide(guide_id: str) -> Optional[Dict[str, Any]]:
    """Return full guide content by guide_id (or None if not found)."""
    target = (guide_id or "").strip()
    for guide in get_all_guides():
        if guide.guide_id == target:
            return {
                "guide_id": guide.guide_id,
                "uri": guide.uri,
                "title_en": guide.title_en,
                "title_zh_hant": guide.title_zh_hant,
                "summary": guide.summary,
                **_localize_guide_meta(guide),
                "last_verified": guide.last_verified,
                "statutory_basis": guide.statutory_basis,
                "sources": list(guide.sources),
                "content_md": guide.content_md,
            }
    return None


def get_guide_by_uri(uri: str) -> Optional[KnowledgeGuide]:
    """Resolve an MCP resource URI (`empf://guides/<guide_id>`) to its KnowledgeGuide."""
    prefix = "empf://guides/"
    if not uri.startswith(prefix):
        return None
    target = uri[len(prefix) :].strip()
    for guide in get_all_guides():
        if guide.guide_id == target:
            return guide
    return None


def search_employer_knowledge(query: str, *, limit: int = 3) -> Dict[str, Any]:
    """Search offline MPF/eMPF employer guides in English, Traditional/Simplified Chinese, or Cantonese."""
    all_guides = get_all_guides()
    cleaned, terms = _extract_query_terms(query)
    if not cleaned:
        return {
            "ok": True,
            "query": "",
            "statutory_basis_as_of": STATUTORY_BASIS_AS_OF,
            "match_count": min(len(all_guides), max(1, limit)),
            "matches": list_employer_guides()[: max(1, limit)],
        }

    scored: List[Tuple[int, KnowledgeGuide]] = []
    for guide in all_guides:
        score = 0
        loc = _localize_guide_meta(guide)
        title_blob = f"{guide.title_en} {guide.title_zh_hant} {loc['title_zh_hans']}".lower()
        kw_blob = " ".join(guide.keywords).lower()
        body_blob = f"{guide.summary}\n{loc['summary_zh_hant']}\n{loc['summary_zh_hans']}\n{guide.content_md}".lower()

        if cleaned in kw_blob:
            score += 20
        if cleaned in title_blob:
            score += 15
        if cleaned in body_blob:
            score += 8

        for kw in guide.keywords:
            kw_low = kw.lower()
            if len(kw_low) >= 2 and kw_low in cleaned:
                score += 12

        for term in terms:
            if term in kw_blob:
                score += 5
            if term in title_blob:
                score += 4
            if term in body_blob:
                score += 2

        if score > 0:
            scored.append((score, guide))

    scored.sort(key=lambda pair: (-pair[0], pair[1].guide_id))
    top = scored[: max(1, limit)]
    return {
        "ok": True,
        "query": query.strip(),
        "statutory_basis_as_of": STATUTORY_BASIS_AS_OF,
        "staleness_warning": get_staleness_warning(),
        "disclaimer": "Reference guidance only — verify latest MPFA, Labour Department, and Cap. 485/57 announcements before filing.",
        "match_count": len(top),
        "matches": [
            {
                "guide_id": g.guide_id,
                "uri": g.uri,
                "score": score,
                "title_en": g.title_en,
                "title_zh_hant": g.title_zh_hant,
                "summary": g.summary,
                **_localize_guide_meta(g),
                "last_verified": g.last_verified,
                "statutory_basis": g.statutory_basis,
                "sources": list(g.sources),
                "content_md": g.content_md,
            }
            for score, g in top
        ],
    }
