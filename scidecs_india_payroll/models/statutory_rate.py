# -*- coding: utf-8 -*-
import math
from decimal import Decimal, ROUND_HALF_UP

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .compat import sql_constraints


def rupee(amount):
    """Round to the nearest rupee, halves up (EPFO, PT and TDS practice)."""
    return float(Decimal(str(round(amount or 0.0, 6))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def rupee_up(amount):
    """Round up to the next rupee (ESI contributions)."""
    return float(math.ceil(round(amount or 0.0, 6)))


class InPayrollStatutoryRate(models.Model):
    """PF and ESI parameters, effective from ``date_from`` until the next record.

    The record whose ``date_from`` is the latest on or before a payslip's
    period end applies to the whole month.
    """

    _name = "in.payroll.statutory.rate"
    _description = "India Payroll: PF and ESI Rates"
    _order = "date_from desc"

    name = fields.Char(required=True)
    date_from = fields.Date("Effective from", required=True)
    reference = fields.Char(help="Notification or circular the figures come from.")
    note = fields.Text()

    # Wage definition (Code on Wages / Code on Social Security, 2020)
    apply_wage_rule = fields.Boolean(
        "Apply 50% wage rule", default=True,
        help="Statutory wages are Basic + DA. If the excluded parts (HRA, allowances...) are more "
             "than the given share of total pay, the excess is added back to wages.")
    wage_rule_percent = fields.Float("Max. excluded share (%)", default=50.0)

    # Provident fund
    pf_wage_ceiling = fields.Float("PF wage ceiling", required=True)
    pf_employee_rate = fields.Float("Employee EPF (%)", default=12.0)
    pf_employer_rate = fields.Float("Employer PF total (%)", default=12.0)
    eps_rate = fields.Float("EPS (%)", default=8.33)
    eps_age_limit = fields.Integer("No EPS from age", default=58)
    edli_rate = fields.Float("EDLI (%)", default=0.5)
    pf_admin_rate = fields.Float("PF admin charges (%)", default=0.5)

    # ESI
    esi_employee_rate = fields.Float("ESI employee (%)", default=0.75)
    esi_employer_rate = fields.Float("ESI employer (%)", default=3.25)
    esi_wage_ceiling = fields.Float("ESI wage ceiling", default=21000.0)
    esi_wage_ceiling_disabled = fields.Float("ESI ceiling, persons with disability", default=25000.0)
    esi_daily_wage_exempt = fields.Float(
        "Employee share waived up to daily wage", default=176.0,
        help="No employee ESI share when the average daily wage is at or below this amount; "
             "the employer still pays.")
    esi_wage_base = fields.Selection(
        [("code", "Statutory wages (Code definition)"), ("gross", "Gross pay")],
        string="ESI wage base", default="code", required=True)

    sql_constraints(locals(), ("date_from_unique", "unique(date_from)",
                               "Only one PF/ESI rate set can start on a given date."))

    @api.model
    def rate_for(self, on_date):
        rate = self.search([("date_from", "<=", on_date)], order="date_from desc", limit=1)
        if not rate:
            raise UserError(_("No PF/ESI rate set is effective on %s. Add one under "
                              "India Payroll > Configuration.", on_date))
        return rate

    def statutory_wages(self, basic_da, gross):
        """Wages under the Code: Basic + DA, plus any excess of exclusions over the limit."""
        self.ensure_one()
        if not self.apply_wage_rule or gross <= 0:
            return basic_da
        max_excluded = gross * self.wage_rule_percent / 100.0
        excluded = gross - basic_da
        if excluded > max_excluded:
            return rupee(basic_da + (excluded - max_excluded))
        return basic_da
