# -*- coding: utf-8 -*-
from odoo import api, fields, models

from .compat import sql_constraints
from .tax_year import REGIMES


class InPayrollTaxDeclaration(models.Model):
    """What an employee declares for TDS in one tax year."""

    _name = "in.payroll.tax.declaration"
    _description = "India Payroll: Employee Tax Declaration"
    _inherit = ["mail.thread"]
    _order = "tax_year_id desc, employee_id"

    employee_id = fields.Many2one("hr.employee", required=True, index=True)
    company_id = fields.Many2one("res.company", related="employee_id.company_id", store=True)
    currency_id = fields.Many2one("res.currency", related="company_id.currency_id")
    tax_year_id = fields.Many2one("in.payroll.tax.year", required=True)
    regime = fields.Selection(REGIMES, default="new", required=True, tracking=True)

    rent_monthly = fields.Monetary("Rent paid per month", tracking=True)
    metro = fields.Boolean("Lives in a metro city",
                           help="Delhi, Mumbai, Kolkata or Chennai: 50% of Basic + DA instead of 40%.")
    sec_80c = fields.Monetary("80C investments", tracking=True,
                              help="Excluding employee EPF, which is added automatically.")
    sec_80d = fields.Monetary("80D health insurance", tracking=True)
    sec_80ccd1b = fields.Monetary("80CCD(1B) NPS", tracking=True)
    other_deductions = fields.Monetary("Other Chapter VI-A deductions", tracking=True)
    home_loan_interest = fields.Monetary("Home-loan interest (self-occupied)", tracking=True)

    previous_income = fields.Monetary(
        "Salary earlier this year", tracking=True,
        help="Taxable salary paid this tax year by a previous employer or before payroll moved "
             "to Odoo.")
    previous_tds = fields.Monetary("TDS deducted on it", tracking=True)
    previous_pt = fields.Monetary("Professional tax deducted on it")
    previous_epf = fields.Monetary("Employee EPF deducted on it")

    sql_constraints(locals(), ("employee_year_unique", "unique(employee_id, tax_year_id)",
                               "One declaration per employee and tax year."))

    @api.depends("employee_id", "tax_year_id")
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = "%s %s" % (rec.employee_id.name or "", rec.tax_year_id.name or "")
