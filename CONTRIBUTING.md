# Contributing

Thank you for contributing to `empf-employer-payroll-mcp`!

## Hard Security & Compliance Rules

Please **never** open issues, PRs, or commits containing:
- Real employee payroll files, names, HKIDs, bank account numbers, or salaries
- Gated eMPF / MPFA Technical Specification PDFs or verbatim proprietary schemas
- OAuth tokens, Sandbox credentials, or client secrets
- Reverse-engineered private `portal.empf.org.hk` endpoints or iAM Smart / OTP bypasses

All test fixtures under `examples/` must be 100% fictional.

## Running Tests

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```
