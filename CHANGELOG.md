# Changelog

## 1.1.2 (December 2026)

- After an install or upgrade from Apps, an administrator can leave an email or phone number for update alerts and set-up help. It is asked once and can be skipped
- Clearer labels on the payroll run, payslip and PF and ESI rate screens: short column headings that are no longer cut off, "From" and "To" for the run's dates, and the payroll run shown on each payslip line instead of a date
- New store page and banner

## 1.1.1 (24 December 2026)

- **Update to-do:** when a newer version or a critical fix is out, each administrator gets one to-do per
  version in Odoo's activity menu, with the download link and steps. It is removed after the upgrade.
  Turning off alerts in India Payroll > Configuration > Updates & Alerts stops it.

## 1.1.0 (21 December 2026)

- **Updates & Alerts** (India Payroll > Configuration > Updates & Alerts): shows when a newer version or a critical bug fix is
  waiting for this database. Register an email and phone / WhatsApp (optional) to be told about
  critical fixes.
- **Usage reporting:** to check for updates the app reports once a day to Scidecs: an install ID,
  the Odoo address, the Odoo company names and country, Odoo and app versions, user counts,
  the number of employees, salary structures, payroll runs, payslips and tax declarations, and the alert contact if entered. Never employee names, salaries, PAN, UAN, bank details or any payslip amount.
  Turn it off on the same screen.

## 1.0.0 (20 December 2026)

First release for Odoo 18, 19 and 20 Community.

- Salary structures with effective dates.
- Monthly payroll runs and payslips with loss-of-pay proration.
- PF (EPF, EPS, EDLI, admin charges) with the wage ceiling and the EPFO ECR file.
- ESI with the wage ceiling, contribution-period cover and low-wage waiver.
- Professional tax slabs for Maharashtra, Karnataka, Telangana and Gujarat.
- TDS on salary under the new and old regimes, with employee tax declarations.
- Payslip PDF and email; salary register PDF, list and pivot.
- Effective-dated rate tables: PF ceiling ₹15,000, then ₹25,000 from 17 Sep 2026; labour-code
  wage rule from 21 Nov 2025; tax years 2025-26 and 2026-27.
- 33 automated tests with worked salary examples.
