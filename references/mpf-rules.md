# Hong Kong MPF Statutory Rules (Monthly-Paid Regular Employees)

Source: Mandatory Provident Fund Schemes Authority (`mpfa.org.hk`). Always confirm whether statutory caps have been amended after 2026 before filing.

## 1. Minimum & Maximum Relevant Income (Monthly)

| Monthly Relevant Income (HKD) | Employer Mandatory (ERMC) | Employee Mandatory (EEMC) |
|---|---|---|
| `< $7,100` | `5%` of relevant income | **`$0.00`** (exempt) |
| `$7,100` to `$30,000` (inclusive) | `5%` of relevant income | `5%` of relevant income |
| `> $30,000` | **`$1,500.00`** (capped) | **`$1,500.00`** (capped) |

Use `Decimal` arithmetic (never IEEE 754 binary floats) rounded half-up to 2 decimal places (`0.01`).

## 2. Statutory Contribution Day

- For monthly-paid regular employees, the statutory contribution day is the **10th day of the following month** (after the relevant contribution period ends).
- Late submissions or unpaid contributions may trigger statutory surcharges.

## 3. Common Employee Status Codes

| Code | Meaning | Typical Review Check |
|---|---|---|
| `N` | New employee / enrolment | Verify employment start date and 30-day employee contribution holiday |
| `E` | Existing employee | Standard monthly ERMC / EEMC check |
| `T` | Terminated employee | Verify last date of employment and final relevant income / severance treatment |

## 4. Edge Cases Requiring Human Verification

`empf_employer/validator.py` and `empf_employer/rules.py` intentionally flag these instead of silently overriding non-standard schemes:
- **30-day contribution holiday for new regular employees (`N`)**: Employer contributes from Day 1; employee is exempt for the first 30 calendar days of employment and any incomplete payroll period immediately following the 30th day (for standard calendar-month wage cycles, employee mandatory contributions commence in the first full calendar month strictly after the 30th day). Note that eMPF bulk upload webinar guidance indicates leaving `EEMC` **blank** (rather than `0`) during the contribution holiday avoids upload error reports — confirm against your active downloaded template's instruction sheet, and configure `zero_ee_as_blank_for_statuses` in your local `empf_employer` JSON mapping profile accordingly.
- **Casual employees / Industry Schemes**: Separate daily-rated contribution scales apply.
- **Non-monthly pay cycles** (weekly, bi-weekly, daily): Different min/max thresholds apply.
- **Voluntary Contributions (VC / TVC)**: Governed by the employer's scheme rules rather than statutory caps.
- **Schemes not yet onboarded to eMPF**: Verify the scheme is active on eMPF before preparing upload files.
