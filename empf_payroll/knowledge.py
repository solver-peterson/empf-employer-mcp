"""Offline Hong Kong Employer & HR MPF / eMPF Knowledge Base (zero-dependency).

All statutory explanations are grounded strictly in public MPFA (`mpfa.org.hk`) and
eMPF (`empf.org.hk`) guidance. Always check official MPFA/eMPF announcements for
legislative updates or scheme-specific rules.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass(frozen=True)
class KnowledgeGuide:
    """One structured, offline guide exposed via MCP tools, MCP resources, and CLI."""

    guide_id: str
    title_en: str
    title_zh_hant: str
    summary: str
    keywords: Tuple[str, ...]
    sources: Tuple[str, ...]
    content_md: str

    @property
    def uri(self) -> str:
        return f"empf://guides/{self.guide_id}"


GUIDES: Tuple[KnowledgeGuide, ...] = (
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
            "part time",
            "casual employee",
            "construction",
            "catering",
            "domestic helper",
            "domestic employee",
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
            "行業計劃",
            "飲食",
            "建造",
            "家傭",
            "外傭",
            "什么时候要供",
            "不用供",
            "免供",
        ),
        sources=(
            "https://www.mpfa.org.hk/",
            "https://www.empf.org.hk/",
        ),
        content_md="""# Who Must Join & Contribute vs. Who Is Exempt (誰須供款／誰獲豁免)

> **Reference notice**: Grounded in public MPFA rules. Verify individual edge cases (e.g., overseas expatriates under the 13-month / overseas retirement scheme exemptions or ORSO-exempt schemes) directly on `mpfa.org.hk`.

## 1. General Regular Employees (一般僱員 — 全職及兼職皆適用)
- **Age 18 to 64** (i.e. aged 18 and under 65) employed continuously for **60 calendar days or more** (full-time **or part-time**):
  - **MUST enrol** within the first **60 calendar days** of employment.
  - **Employer mandatory contribution (ERMC)** starts from **Day 1** of employment.
  - **Employee mandatory contribution (EEMC)** starts after the statutory 30-day contribution holiday (see `new-hire-60-and-30-days`).
- **Employed for less than 60 calendar days** (non-construction/non-catering regular employee):
  - Generally **NOT required** to enrol in an MPF scheme.
  - *Warning*: The 60-day count is based on the **employment relationship in calendar days**, NOT the number of working days or hours worked (a part-time employee working 1 day per week under a continuous 60-day contract still counts!).

## 2. Common Exempt Persons (常見豁免人士 — 無須強制供款)
- **Under age 18** or **aged 65 or above**.
- **Domestic employees** (家庭傭工／外傭 working in private households).
- **Self-employed licensed hawkers** (持牌小販).
- **Persons covered by statutory pension/provident fund schemes** (e.g. civil servants, subsidized/grant school teachers) or **MPF-exempted ORSO schemes**.
- **Overseas persons** entering Hong Kong for employment for **not more than 13 months**, or who are already covered by an overseas retirement scheme.

## 3. Casual Employees in Construction & Catering (建造業及飲食業臨時僱員)
- Aged 18–64 hired on a **day-to-day basis** or for a fixed period of **less than 60 days** in the **construction** or **catering** industry.
- **Even if hired for 1 single day**, the employer MUST enrol them (typically under an **Industry Scheme 行業計劃**) and make contributions using the separate daily-rated statutory scale.
- *Tool boundary*: `empf_payroll` calculates monthly-paid regular employees only; casual/industry-scheme daily scales require separate verification.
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
            "minimum",
            "maximum",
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
            "強制性供款",
            "自願性供款",
            "計算",
            "點計",
            "怎么算",
            "有关入息",
        ),
        sources=(
            "https://www.mpfa.org.hk/",
        ),
        content_md="""# Monthly Relevant Income Thresholds (月薪有關入息上下限)

For standard **monthly-paid regular employees** (confirm on `mpfa.org.hk` if statutory caps are amended after 2026):

| Monthly Relevant Income (HKD) | Employer Mandatory (ERMC) | Employee Mandatory (EEMC) |
|---|---|---|
| **Less than `$7,100`** | **`5%`** of relevant income | **`$0.00`** (Employee exempt!) |
| **`$7,100` to `$30,000`** (inclusive) | **`5%`** of relevant income | **`5%`** of relevant income |
| **More than `$30,000`** | **`$1,500.00`** (capped) | **`$1,500.00`** (capped) |

## Common Boss / HR Misconception
- **Myth**: "Staff earning under $7,100 don't need MPF at all."
- **Fact**: **FALSE!** Even when monthly relevant income is below `$7,100`, only the **employee** is exempt from EEMC (`$0.00`). The **employer STILL MUST pay 5% ERMC** (e.g., for `$6,500`, employer pays `$325.00`, employee pays `$0.00`).

## What Counts as Relevant Income?
- Includes wages, salary, leave pay, fees, commissions, bonuses, gratuities, perquisites, or allowances expressed in monetary terms paid or payable by an employer to an employee.
- Excludes severance payments (遣散費) and long service payments (長期服務金) under the Employment Ordinance.

## Voluntary Contributions (ERVC / EEVC)
- Voluntary contributions are governed by the employer's scheme rules rather than the `$7,100`/`$30,000` statutory caps.
- `empf_payroll` validates optional `er_voluntary`/`ee_voluntary` (`ERVC`/`EEVC`) columns as non-negative HKD decimals and preserves them separately from statutory ERMC/EEMC.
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
            "免供期",
        ),
        sources=(
            "https://www.mpfa.org.hk/",
            "https://www.empf.org.hk/system-integration/hrsystem_payroll_integration?language_id=1",
        ),
        content_md="""# New Hires: 60-Day Enrolment & 30-Day Contribution Holiday (新入職僱員規則)

## 1. Two Different Timelines (不要混淆「60日」與「30日」)
1. **60-Day Enrolment Rule (登記期)**: Employer must enrol a regular employee (aged 18–64) into an MPF scheme within the first **60 calendar days** of employment.
2. **30-Day Employee Contribution Holiday (僱員免供期)**:
   - **Employer (ERMC)**: MUST calculate and pay from **Day 1** of employment (NO holiday for employers!).
   - **Employee (EEMC)**: Exempt for:
     - the **first 30 calendar days** of employment (`start_date` to `start_date + 29 days`), **AND**
     - the **first incomplete wage period** immediately following the 30th day (for monthly or shorter wage periods).

## 2. Official MPFA Calendar-Month Example
- **Date of Employment**: `16 January`
- **Wage Period**: 1st to last day of each calendar month
- **First 30 calendar days**: `16 Jan` to `14 Feb` → Employee exempt.
- **First incomplete wage period after Day 30**: `15 Feb` to `28 Feb` → Employee ALSO exempt.
- **Employee EEMC starts**: **`1 March`** (first complete calendar month strictly after Day 30).
- **Employer ERMC**: Payable for `16–31 Jan`, `1–28 Feb`, and `1–31 Mar` (from Day 1).

You can verify any hire date locally with `calculate_mpf` (pass `start_date` + `period`) or CLI:
`python3 -m empf_payroll calc --income 20000 --start-date 2026-01-16 --period 2026-02`

## 3. eMPF Bulk Upload Tip: Leave EEMC Blank During Contribution Holiday
- Public eMPF bulk upload webinar guidance notes that when an employee is in their contribution holiday, **ERMC is required**, while **EEMC should be left blank (`""`) rather than `0`** to avoid bulk upload error reports.
- Confirm this against your downloaded official template's instruction sheet. In `empf_payroll`, setting `"zero_ee_as_blank_for_statuses": ["N"]` in your local JSON mapping profile handles this automatically.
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
            "default",
            "surcharge",
            "penalty",
            "5%",
            "供款日",
            "幾號交",
            "幾時交",
            "10號",
            "10日",
            "星期六",
            "星期日",
            "公眾假期",
            "紅日",
            "八號風球",
            "黑雨",
            "順延",
            "遲交",
            "遲供",
            "罰款",
            "附加費",
            "逾期",
            "滞纳金",
        ),
        sources=(
            "https://www.mpfa.org.hk/",
        ),
        content_md="""# Statutory Contribution Day & Late Surcharge (法定供款日與遲交罰則)

## 1. Monthly Contribution Day (每月10日)
- For monthly-paid regular employees, the statutory contribution day is the **10th day of the following month** (e.g., December 2026 contributions are due on **10 January 2027**).
- Both the **remittance statement (供款結算書)** and **full contribution payment** must be submitted on or before the contribution day.

## 2. Automatic Extension Rule (順延規則)
If the 10th day falls on any of the following, the contribution day is automatically extended to the **next day that is none of those days**:
- A **Saturday**
- A **public holiday** (including Sundays)
- A **gale warning day** (Typhoon Signal No. 8 or above) or **black rainstorm warning day**
- A day when eMPF Platform service is suspended (where applicable under official notice)

`empf_payroll` automatically flags when the 10th falls on a Saturday or Sunday (`contribution_due_note`), and reminds HR to check Hong Kong gazetted public holidays.

## 3. Late Contribution Consequences (遲交後果)
- Late or underpaid mandatory contributions trigger a **5% statutory surcharge** on the default amount (credited to the affected employee's MPF account).
- Persistent default or failure to enrol employees can lead to financial penalties and prosecution under the MPF Schemes Ordinance.
""",
    ),
    KnowledgeGuide(
        guide_id="termination-checklist",
        title_en="Employee Termination Checklist (Last Working Day, Final Pay & Reporting)",
        title_zh_hant="員工離職處理清單（最後受僱日、尾糧計算與申報提醒）",
        summary=(
            "Checklist for handling terminated employees (status T): last date of employment, "
            "final relevant income, statutory notice deadline, and severance/LSP reminders."
        ),
        keywords=(
            "termination",
            "terminated",
            "resign",
            "last working day",
            "last day",
            "cessation",
            "final pay",
            "severance",
            "long service payment",
            "lsp",
            "status T",
            "離職",
            "辭職",
            "解僱",
            "最後一日",
            "最後受僱日",
            "尾糧",
            "遣散費",
            "長期服務金",
            "對沖",
            "离职",
        ),
        sources=(
            "https://www.mpfa.org.hk/",
            "https://www.empf.org.hk/",
        ),
        content_md="""# Employee Termination Checklist (員工離職處理清單)

When an employee leaves (marked as status `T` in your monthly payroll CSV):

1. **Record the exact Last Date of Employment (`termination_date`, `YYYY-MM-DD`)**:
   - `empf_payroll` validates that `termination_date` is a real calendar date and is NOT earlier than `start_date` (`TERMINATION_BEFORE_START`), and warns if status `T` is missing `termination_date` (`TERMINATION_DATE_MISSING`).
2. **Calculate Final Relevant Income carefully**:
   - Include final salary, accrued annual leave pay, commission, and taxable monetary allowances.
   - **Exclude** statutory severance payment (遣散費) and long service payment (長期服務金) from Relevant Income.
3. **Report termination on time**:
   - Notify eMPF of the employee's cessation of employment on or before the **10th day of the month following the month of termination** (normally reported via the monthly remittance statement / Bulk Upload termination columns on `portal.empf.org.hk`).
4. **Severance / Long Service Payment (遣散費／長期服務金)**:
   - Note Hong Kong's abolition of MPF offsetting arrangements effective 1 May 2025 (transition rules apply for pre-transition vs post-transition portions). Always verify LSP/SP handling separately with your payroll adviser or Labour Department / eMPF guidelines.
""",
    ),
    KnowledgeGuide(
        guide_id="empf-bulk-upload-workflow",
        title_en="Step-by-Step Monthly Workflow for Bosses & HR (Local Tool + eMPF Bulk Upload)",
        title_zh_hant="老闆／HR 每月實戰操作教學（本機檢核 ＋ 範本映射 ＋ 積金易批量上載）",
        summary=(
            "End-to-end practical guide showing how an SME employer or HR team uses this MCP "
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
            "boss",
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
            "老闆",
            "積金易",
            "怎么用",
            "教程",
            "批量上传",
        ),
        sources=(
            "https://www.empf.org.hk/system-integration/hrsystem_payroll_integration?language_id=1",
            "https://portal.empf.org.hk/",
        ),
        content_md="""# Step-by-Step Monthly Workflow for Bosses & HR (僱主／HR 每月操作教學)

## One-Time Setup (首次設定，只需一次)
1. **Download your blank official template**: Log in to `portal.empf.org.hk` (Manage Contributions → Bulk Upload) and download the latest official **Simplified Template (WITH Built-in Checking)** (or export its blank CSV header row locally).
2. **Inspect headers safely**: Ask your AI assistant to run `inspect_template_headers` on your blank CSV template (reads ONLY the header row; zero data rows read).
3. **Draft & review your local mapping profile**: Run `draft_mapping_profile` to save a `.local.json` file outside Git (e.g. `~/Documents/mpf/empf_profile.local.json`), confirm every mapped column, date format, status code, and any fixed scheme/payroll-group fields, then check it with `validate_mapping_profile`.

## Monthly Payroll Routine (每月出糧流程)
1. **Export monthly payroll CSV locally**: Export from Excel/Xero/QuickBooks/HR software (common HK headers like `Staff No`, `Relevant Income (HKD)`, `ERMC`, `EEMC`, `Date of Employment` work out of the box).
2. **Validate locally via AI (Zero PII leaked)**:
   - Ask AI to call `validate_payroll_csv` on your local file path + `period` (e.g. `2026-12`).
   - AI receives **only anonymized totals, status counts, due-date notes, and row error codes** — NEVER employee names, HKIDs, or individual salaries.
3. **Fix any errors & review warnings**: Check each flagged row number in your local CSV (especially `NEW_HIRE_HOLIDAY_REVIEW`, `ER_CONTRIBUTION_MISMATCH`, `EE_CONTRIBUTION_MISMATCH`).
4. **Dry-run & export mapped CSV**:
   - Run `export_mapped_template_csv` with `dry_run: true` first to verify column coverage, then run with `dry_run: false` to atomically write your upload CSV (source files are never overwritten).
5. **Human review & manual upload on `portal.empf.org.hk`**:
   - Open the exported CSV locally, fill in any unmapped manual columns listed in the summary, verify totals (optionally via the official Simplified Template's built-in checking), and submit & pay manually on `portal.empf.org.hk` on or before the 10th of the next month.
""",
    ),
    KnowledgeGuide(
        guide_id="error-codes-and-privacy",
        title_en="Validation Error Codes Handbook & PDPO Privacy Guardrails",
        title_zh_hant="驗證錯誤碼排錯手冊與私隱安全守則（PDPO）",
        summary=(
            "Reference guide to every error and warning code emitted by empf_payroll, plus why "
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
        sources=(
            "https://www.empf.org.hk/",
        ),
        content_md="""# Validation Error Codes Handbook & Privacy Guardrails (錯誤碼排錯與私隱須知)

## 1. Hard Errors (必須修正才可匯出)
- `MISSING_EMPLOYEE_REF` / `DUPLICATE_EMPLOYEE_REF`: Empty or duplicate staff ID in the same monthly file.
- `INVALID_STATUS`: Status must be `N` (New), `E` (Existing), or `T` (Terminated) (common words like `New`/`Active`/`Terminated` are auto-normalized).
- `INVALID_RELEVANT_INCOME`: Relevant income is blank, non-numeric, or negative.
- `INVALID_START_DATE` / `INVALID_TERMINATION_DATE`: Must be a real `YYYY-MM-DD` calendar date (e.g. `2026-02-31` is rejected).
- `TERMINATION_BEFORE_START`: `termination_date` is earlier than `start_date`.
- `ER_CONTRIBUTION_MISMATCH`: Declared ERMC does not match exact `Decimal` 5% (capped at `$1,500.00`).
- `EE_CONTRIBUTION_MISMATCH`: Declared EEMC does not match statutory calculation (or `0.00` declared for a `N` employee past the calendar-month 30-day holiday).
- `INVALID_ER_VOLUNTARY` / `INVALID_EE_VOLUNTARY`: Optional voluntary contribution is invalid or negative.

## 2. Advisory Warnings (不阻擋匯出，但建議人工覆核)
- `NEW_HIRE_HOLIDAY_REVIEW`: Status `N` row — verify the 30-day employee contribution holiday against your actual wage cycle.
- `NEW_HIRE_HOLIDAY_ZERO_EE`: Status `N` row with declared EEMC `0.00` inside the contribution holiday window (check whether your official template expects EEMC to be blank instead of `0`).
- `TERMINATION_DATE_MISSING`: Status `T` row without `termination_date`.
- `START_DATE_AFTER_PERIOD` / `TERMINATION_BEFORE_PERIOD`: Date falls outside the declared contribution period.
- `POTENTIAL_CSV_FORMULA`: `employee_ref` starts with `=`, `+`, `@`, or tab (Excel formula-injection risk).

## 3. Why There Is NO Employee Database (為何刻意不設員工資料庫？)
- This tool is **stateless by design** to protect Hong Kong employers under the **Personal Data (Privacy) Ordinance (PDPO)**.
- Employee payroll files remain strictly on your own computer; AI assistants only see allowlisted aggregate totals and error codes (`anonymize_summary=true` by default).
""",
    ),
)

_GUIDES_BY_ID: Dict[str, KnowledgeGuide] = {g.guide_id: g for g in GUIDES}
_TOKEN_RE = re.compile(r"[a-z0-9_]+|[\u4e00-\u9fff]+", re.IGNORECASE)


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
        # Add CJK bigrams so natural Chinese/Cantonese questions match accurately
        if len(tok) >= 2 and all("\u4e00" <= ch <= "\u9fff" for ch in tok):
            for i in range(len(tok) - 1):
                bg = tok[i : i + 2]
                if bg not in seen:
                    terms.append(bg)
                    seen.add(bg)
    return cleaned, terms


def list_employer_guides() -> List[Dict[str, Any]]:
    """Return lightweight metadata for all offline employer/HR MPF guides."""
    return [
        {
            "guide_id": g.guide_id,
            "uri": g.uri,
            "title_en": g.title_en,
            "title_zh_hant": g.title_zh_hant,
            "summary": g.summary,
            "sources": list(g.sources),
        }
        for g in GUIDES
    ]


def get_employer_guide(guide_id: str) -> Optional[Dict[str, Any]]:
    """Return full guide content by guide_id (or None if not found)."""
    guide = _GUIDES_BY_ID.get((guide_id or "").strip())
    if guide is None:
        return None
    return {
        "guide_id": guide.guide_id,
        "uri": guide.uri,
        "title_en": guide.title_en,
        "title_zh_hant": guide.title_zh_hant,
        "summary": guide.summary,
        "sources": list(guide.sources),
        "content_md": guide.content_md,
    }


def get_guide_by_uri(uri: str) -> Optional[KnowledgeGuide]:
    """Resolve an MCP resource URI (`empf://guides/<guide_id>`) to its KnowledgeGuide."""
    prefix = "empf://guides/"
    if not uri.startswith(prefix):
        return None
    return _GUIDES_BY_ID.get(uri[len(prefix) :].strip())


def search_employer_knowledge(query: str, *, limit: int = 3) -> Dict[str, Any]:
    """Search offline MPF/eMPF employer guides using English, Traditional/Simplified Chinese, or Cantonese terms."""
    cleaned, terms = _extract_query_terms(query)
    if not cleaned:
        return {
            "ok": True,
            "query": "",
            "match_count": len(GUIDES),
            "matches": list_employer_guides()[: max(1, limit)],
        }

    scored: List[Tuple[int, KnowledgeGuide]] = []
    for guide in GUIDES:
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
        "match_count": len(top),
        "matches": [
            {
                "guide_id": g.guide_id,
                "uri": g.uri,
                "score": score,
                "title_en": g.title_en,
                "title_zh_hant": g.title_zh_hant,
                "summary": g.summary,
                "sources": list(g.sources),
                "content_md": g.content_md,
            }
            for score, g in top
        ],
    }
