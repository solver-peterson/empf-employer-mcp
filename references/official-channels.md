# Official eMPF Employer Integration Channels

All URLs and requirements below are grounded in official `empf.org.hk` and `mpfa.org.hk` public pages (verified December 2026). Re-check live portal notices before production onboarding.

## 1. Two Official Channels Compared

| Channel | Best For | Mandatory Pre-Testing | Format / Protocol | Production Submission |
|---|---|---|---|---|
| **Standardized Data File / Bulk Upload** | SME employers, accounting teams, open-source local tooling | **No** formal API integration test required | Official Excel (`.xlsx`) / `.csv` templates (e.g., *Simplified Template with Built-in Checking*) | Upload manually in [eMPF Employer Portal](https://portal.empf.org.hk/) |
| **Direct API Integration (Payroll Software Solutions)** | Payroll SaaS vendors, HR outsourcers, large enterprises | **Yes** — mandatory scenario-based API Integration Test | Direct system-to-system API (OAuth 2.0 + official schemas) | Automated backend transmission after accreditation |

Both channels support:
- Remittance statements (MPF contributions)
- New employee enrolments (`N`)
- Employee terminations (`T`)

## 2. Official API Onboarding Workflow (Gated)

1. **Request Technical Specifications (eForm)**
   - Submit corporate/developer details at: `https://www.mpfa.org.hk/en/empf/signuphrintegration`
   - Public guidance indicates requests are typically processed within **7 working days**.
   - **Important:** Official specifications are *not* publicly downloadable open-source specs. Do **not** commit or redistribute received PDFs/schemas in a public repository.
2. **Sign up for the eMPF Payroll Sandbox**
   - Register at: `https://www.mpfa.org.hk/en/empf/signup-api-integrationtest`
   - Test connectivity, OAuth access token lifecycle, standardized payload schemas, and error handling without touching production data.
3. **Pass the Mandatory API Integration Test**
   - Required before going live with API integration.
   - Organizations using Bulk Upload / Standardized Data Files only do **not** need to take this test.
4. **Go-Live Governance**
   - Payroll vendors/outsourcers do not necessarily need their own eMPF user account just to submit on behalf of clients, but must comply with eMPF platform terms, security requirements, and Hong Kong Personal Data (Privacy) Ordinance (PDPO) obligations.

## 3. What an Open-Source Repo CAN vs CANNOT Include

**Safe to open-source (MIT):**
- Local statutory validators & Decimal calculation checks
- Anonymized error reporting (zero employee PII)
- Normalized intermediate CSV builders mapped against user-provided templates
- Clean adapter *interfaces* (abstract protocols) so certified enterprises can plug in their own privately licensed eMPF API credentials
- Onboarding checklists linking only to public official URLs

**Must NEVER be placed in a public repo:**
- Gated eMPF Technical Specification PDFs or verbatim proprietary schemas
- Reverse-engineered private `portal.empf.org.hk` endpoints or session replay scripts
- iAM Smart / OTP bypasses
- Any real employer account IDs, employee HKIDs, salaries, tokens, or Sandbox credentials

## 4. Reference Entry Points

- eMPF Official Website: `https://www.empf.org.hk/`
- eMPF Employer Portal: `https://portal.empf.org.hk/`
- Request Technical Specs (MPFA): `https://www.mpfa.org.hk/en/empf/signuphrintegration`
- Payroll Sandbox & API Integration Test Signup (MPFA): `https://www.mpfa.org.hk/en/empf/signup-api-integrationtest`
