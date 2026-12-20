# -*- coding: utf-8 -*-
from odoo import api, fields, models

from .compat import sql_constraints

EARNING_FIELDS = ("basic", "da", "hra", "conveyance", "special_allowance", "other_allowance")


class InPayrollSalary(models.Model):
    """Monthly salary structure of an employee, effective from ``date_from``."""

    _name = "in.payroll.salary"
    _description = "India Payroll: Salary Structure"
    _inherit = ["mail.thread"]
    _order = "employee_id, date_from desc"

    employee_id = fields.Many2one("hr.employee", required=True, index=True, tracking=True)
    company_id = fields.Many2one("res.company", related="employee_id.company_id", store=True)
    currency_id = fields.Many2one("res.currency", related="company_id.currency_id")
    date_from = fields.Date("Effective from", required=True, default=fields.Date.today,
                            tracking=True)
    active = fields.Boolean(default=True)

    basic = fields.Monetary("Basic", tracking=True)
    da = fields.Monetary("Dearness allowance (DA)", tracking=True)
    hra = fields.Monetary("House rent allowance (HRA)", tracking=True)
    conveyance = fields.Monetary("Conveyance allowance", tracking=True)
    special_allowance = fields.Monetary("Special allowance", tracking=True)
    other_allowance = fields.Monetary("Other allowances", tracking=True)
    gross = fields.Monetary("Monthly gross", compute="_compute_gross", store=True)

    pf_mode = fields.Selection(
        [("ceiling", "PF on wages up to the ceiling"),
         ("actual", "PF on actual wages (EPS still capped)"),
         ("none", "Not a PF member")],
        string="PF", default="ceiling", required=True, tracking=True)
    esi_mode = fields.Selection(
        [("auto", "By wage ceiling"), ("exempt", "Not covered")],
        string="ESI", default="auto", required=True, tracking=True)
    pt_state_id = fields.Many2one(
        "res.country.state", "Professional tax state", tracking=True,
        domain="[('country_id.code', '=', 'IN')]",
        help="Leave empty for no professional tax.")

    sql_constraints(locals(), ("employee_date_unique", "unique(employee_id, date_from)",
                               "An employee can have only one salary structure per start date."))

    @api.depends(*EARNING_FIELDS)
    def _compute_gross(self):
        for salary in self:
            salary.gross = sum(salary[name] for name in EARNING_FIELDS)

    @api.depends("employee_id", "date_from")
    def _compute_display_name(self):
        for salary in self:
            salary.display_name = "%s (%s)" % (salary.employee_id.name or "", salary.date_from or "")

    @api.onchange("employee_id")
    def _onchange_employee_state(self):
        if self.employee_id and not self.pt_state_id:
            state = self.employee_id.company_id.state_id
            if state and state.country_id.code == "IN":
                self.pt_state_id = state

    @api.model
    def salary_for(self, employee, on_date):
        return self.search([("employee_id", "=", employee.id), ("date_from", "<=", on_date)],
                           order="date_from desc", limit=1)
