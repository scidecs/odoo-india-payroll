# Indian Payroll for Odoo Community

A free Odoo app (LGPL-3) by [Scidecs](https://www.scidecs.com). It runs Indian monthly payroll on
**Odoo 18, 19 and 20 Community**. Odoo's own Payroll app is Enterprise-only, so this module has its
own small payslip engine. It depends only on `hr` and `mail`, and it doesn't use or clash with
Enterprise `hr_payroll`.

Module folder: [`scidecs_india_payroll/`](scidecs_india_payroll).

## What it does

| Area | Details |
|---|---|
| Salary structures | Monthly Basic, DA, HRA, conveyance, special and other allowances per employee, each with an effective date. PF mode (capped, actual, none), ESI mode, professional-tax state |
| Statutory wages | Basic + DA. When the labour-code rule applies, any excess of the excluded parts over 50% of pay is added back |
| PF | EPF 12% / 12%; EPS 8.33% on wages up to the ceiling, none from age 58; EDLI 0.5%; admin charges 0.5%. EPFO **ECR** text file (11 fields joined by `#~#`, whole rupees, NCP days = loss-of-pay days) |
| ESI | 0.75% / 3.25%, rounded up to the rupee. Wage ceiling (higher for persons with disability). Cover lasts to the end of the contribution period (Apr–Sep, Oct–Mar). Employee share waived at or below the daily-wage limit. Wage base: Code wages or gross, set per rate record |
| Professional tax | Monthly slab bands by state, with gender bands and a February amount. Shipped: Maharashtra, Karnataka, Telangana, Gujarat |
| TDS on salary | New or old regime per employee and tax year. The year's salary is projected: confirmed months + this month + this month's full rate × months left. Deductions: standard deduction, 87A rebate (marginal relief in the new regime), surcharge with marginal relief, 4% cess, taxable income rounded to ₹10. Old regime adds HRA exemption, professional tax, 80C (incl. employee EPF, capped), 80CCD(1B), 80D, other VI-A and home-loan interest. Monthly TDS = (yearly tax − TDS so far) ÷ months left, including salary and TDS from a previous employer |
| Loss of pay | Earnings × paid days ÷ calendar days, each component rounded to the rupee |
| Output | Payslip PDF, payslip email (template with the PDF attached), salary register PDF (A4 landscape), payslip list and pivot |
| Security | *India Payroll / Officer* (implies HR Officer) and *Administrator* groups; multi-company record rules |

## Where the rates live

Rates are data records with an effective date, so a yearly update needs no code change. They are
under *India Payroll › Configuration*:

- **PF and ESI rates** (`in.payroll.statutory.rate`). A payslip uses the record whose start date is the
  latest on or before the last day of the month. Shipped records:
  - 1 Jul 2019: PF ceiling ₹15,000, no wage rule, ESI on gross;
  - 21 Nov 2025: labour codes, 50% wage rule, ESI on Code wages;
  - 17 Sep 2026: PF ceiling ₹25,000, Gazette S.O. 5109(E).
- **Tax years** (`in.payroll.tax.year`), with slabs and surcharge bands per regime: 2025-26 and 2026-27.
- **Professional tax slabs** (`in.payroll.pt.slab`).

Data files are `noupdate`, so upgrading the module never overwrites rates you changed. To add a
rate change, ship a new record with a new `date_from` in a new release.

> The shipped tables are what our research found on 20 December 2026 (sources: EPFO, ESIC, state professional-tax and Income Tax Department notifications). Check
> them against current notifications before running payroll. The module calculates with the tables
> it is given. It doesn't file returns and isn't certified by EPFO, ESIC or the Income Tax Department.

## Using it

1. Install **Indian Payroll for Odoo Community** (needs the Employees app).
2. On each employee, fill in the *India payroll* tab: UAN, PAN, ESIC number. Add a salary structure.
3. Optionally add a **tax declaration** per employee for the tax year (regime, rent, 80C...).
   Without one, the employee is taxed under the new regime.
4. *India Payroll › Payroll runs › New*: pick the month, **Add employees**, enter loss-of-pay days,
   then **Compute** and **Confirm**. Confirm months in order: TDS and ESI build on earlier months.
5. **Email payslips**, download the **EPFO ECR file**, and print the **Salary register**.

## Tests

The tests use worked salary examples, with every expected figure worked out by hand in the test
comments (see `scidecs_india_payroll/tests/`). They cover tax slabs, rebate and marginal relief,
surcharge relief, PF at both ceilings, the 50% wage rule, EPS after 58, PF on actual wages, loss of
pay and the ECR line, ESI continuity and waiver, PT gender and February rules, TDS spreading,
previous-employer income, the run workflow, reports, email and officer access rights.

```bash
odoo-bin -c <conf> -d pay19_t -i scidecs_india_payroll --test-enable \
  --test-tags /scidecs_india_payroll --stop-after-init --no-http
```

Result on 20 Dec 2026: **33 tests, 0 failures** on Odoo 18.0, 19.0 and 20.0 Community. From 1.1.2 the suite has 43 tests, including the update and contact-prompt tests: 0 failures on Odoo 19.0 locally on 25 Dec 2026.

## Branches and Odoo versions

The code is the same on every version. Only the manifest differs:

- `18.0` and `19.0`: `security/ir.model.access.csv` + `security/ir_rule_data.xml`
- `20.0`: `security/ir.access.csv` (Odoo 20 merged access rights and record rules into `ir.access`)

`models/compat.py` handles the other differences: `models.Constraint` vs `_sql_constraints`, and
employee `gender` (18) vs `sex` (19+).

## Usage reporting and update alerts

From 1.1.0 the app reports once a day to Scidecs, and after install, upgrade or a change of the
alert contact, so it can show update and critical-fix alerts in *India Payroll > Configuration > Updates & Alerts*.
From 1.1.1 each administrator also gets one to-do per new version, removed after the upgrade.

After an install or upgrade from Apps, an administrator is asked once for an email or phone number for update alerts and set-up help. *Skip* sends no contact details and you are not asked again. The daily usage report is separate: see it, or turn it off, in Updates & Alerts.

Sent: an install ID (a hash of the database UUID), the Odoo address (`web.base.url`), the Odoo
company names and the main company's country, Odoo and app versions and edition, the number of
companies and internal users, the number of employees, salary structures, payroll runs, payslips and tax declarations, and the alert contact name, email and phone
only if someone entered them.

Never sent: employee names, salaries, PAN, UAN, bank details or any payslip amount.

Choose *Off* on that screen to stop it; nothing is then sent and no alerts are shown. A failed
request never affects the app. The code is in `scidecs_india_payroll/models/scidecs_usage.py`.

## Support

Scidecs (OPC) Pvt Ltd · [www.scidecs.com/contact](https://www.scidecs.com/contact?source=odoo-apps-payroll)
· WhatsApp +91 80951 95951 · hello@scidecs.com
