# -*- coding: utf-8 -*-
from odoo import api, fields, models


class InPayrollPtSlab(models.Model):
    """One professional-tax band of a state schedule.

    All bands of a state sharing the latest ``date_from`` on or before the
    payslip date form the schedule in force. A band matches when the month's
    gross pay is above ``wage_above`` and at most ``wage_upto`` (0 = no upper
    limit). Gender-specific bands win over bands for everyone.
    """

    _name = "in.payroll.pt.slab"
    _description = "India Payroll: Professional Tax Slab"
    _order = "state_id, date_from desc, gender, wage_above"

    state_id = fields.Many2one("res.country.state", required=True,
                               domain="[('country_id.code', '=', 'IN')]")
    date_from = fields.Date("Effective from", required=True)
    gender = fields.Selection([("any", "Everyone"), ("male", "Men"), ("female", "Women")],
                              default="any", required=True)
    wage_above = fields.Float("Monthly gross above", required=True)
    wage_upto = fields.Float("Up to (0 = no limit)")
    amount = fields.Float("Monthly tax", required=True)
    february_amount = fields.Float("February tax (0 = same)",
                                   help="Some states collect a higher amount in February so the "
                                        "year totals the constitutional cap of 2,500.")
    reference = fields.Char()

    @api.model
    def amount_for(self, state, gross, on_date, gender=False):
        if not state or gross <= 0:
            return 0.0
        latest = self.search([("state_id", "=", state.id), ("date_from", "<=", on_date)],
                             order="date_from desc", limit=1)
        if not latest:
            return 0.0
        slabs = self.search([("state_id", "=", state.id), ("date_from", "=", latest.date_from)])
        if gender in ("male", "female") and slabs.filtered(lambda s: s.gender == gender):
            slabs = slabs.filtered(lambda s: s.gender == gender)
        elif slabs.filtered(lambda s: s.gender == "any"):
            slabs = slabs.filtered(lambda s: s.gender == "any")
        else:
            # Only gender-specific bands and no gender on the employee: use men's bands.
            slabs = slabs.filtered(lambda s: s.gender == "male")
        for slab in slabs:
            if gross > slab.wage_above and (not slab.wage_upto or gross <= slab.wage_upto):
                if on_date.month == 2 and slab.february_amount:
                    return slab.february_amount
                return slab.amount
        return 0.0
