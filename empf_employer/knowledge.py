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


def list_employer_guides() -> List[Dict[str, Any]]:
    """Return metadata for all offline employer/HR MPF guides."""
    return [
        {
            "guide_id": g.guide_id,
            "uri": g.uri,
            "title_en": g.title_en,
            "title_zh_hant": g.title_zh_hant,
            "summary": g.summary,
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
        title_blob = f"{guide.title_en} {guide.title_zh_hant}".lower()
        kw_blob = " ".join(guide.keywords).lower()
        body_blob = f"{guide.summary}\n{guide.content_md}".lower()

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
                "last_verified": g.last_verified,
                "statutory_basis": g.statutory_basis,
                "sources": list(g.sources),
                "content_md": g.content_md,
            }
            for score, g in top
        ],
    }
