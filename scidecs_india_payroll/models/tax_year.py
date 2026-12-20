# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .compat import sql_constraints
from .statutory_rate import rupee

REGIMES = [("new", "New regime"), ("old", "Old regime")]


class InPayrollTaxYear(models.Model):
    """Income-tax figures for one tax year (1 April to 31 March)."""

    _name = "in.payroll.tax.year"
    _description = "India Payroll: Tax Year"
    _order = "date_from desc"

    name = fields.Char(required=True)
    date_from = fields.Date(required=True)
    date_to = fields.Date(required=True)
    reference = fields.Char()
    slab_ids = fields.One2many("in.payroll.tax.slab", "tax_year_id", copy=True)
    surcharge_ids = fields.One2many("in.payroll.tax.surcharge", "tax_year_id", copy=True)

    std_deduction_new = fields.Float("Standard deduction (new)", default=75000.0)
    std_deduction_old = fields.Float("Standard deduction (old)", default=50000.0)
    rebate_limit_new = fields.Float("Rebate income limit (new)", default=1200000.0)
    rebate_max_new = fields.Float("Max. rebate (new)", default=60000.0)
    rebate_marginal_new = fields.Boolean("Marginal relief on rebate (new)", default=True)
    rebate_limit_old = fields.Float("Rebate income limit (old)", default=500000.0)
    rebate_max_old = fields.Float("Max. rebate (old)", default=12500.0)
    rebate_marginal_old = fields.Boolean("Marginal relief on rebate (old)")
    cess_rate = fields.Float("Health and education cess (%)", default=4.0)
    limit_80c = fields.Float("80C limit (incl. employee EPF)", default=150000.0)
    limit_80ccd1b = fields.Float("80CCD(1B) limit", default=50000.0)
    limit_home_loan = fields.Float("Home-loan interest limit", default=200000.0)
    hra_metro_percent = fields.Float("HRA exemption, metro (% of Basic+DA)", default=50.0)
    hra_other_percent = fields.Float("HRA exemption, other cities (%)", default=40.0)
    round_taxable_to = fields.Integer("Round taxable income to", default=10)

    sql_constraints(locals(), ("date_from_unique", "unique(date_from)",
                               "Only one tax year can start on a given date."))

    @api.model
    def year_for(self, on_date):
        year = self.search([("date_from", "<=", on_date), ("date_to", ">=", on_date)], limit=1)
        if not year:
            raise UserError(_("No tax year covers %s. Add one under India Payroll > Configuration.",
                              on_date))
        return year

    # ------------------------------------------------------------------ tax maths
    def _slabs(self, regime):
        return sorted((s.lower_limit, s.rate) for s in self.slab_ids if s.regime == regime)

    def slab_tax(self, income, regime):
        self.ensure_one()
        slabs = self._slabs(regime)
        tax = 0.0
        for index, (lower, rate) in enumerate(slabs):
            upper = slabs[index + 1][0] if index + 1 < len(slabs) else None
            if income <= lower:
                break
            band = (min(income, upper) if upper is not None else income) - lower
            tax += band * rate / 100.0
        return tax

    def _tax_before_surcharge(self, income, regime):
        tax = self.slab_tax(income, regime)
        limit = self.rebate_limit_new if regime == "new" else self.rebate_limit_old
        rebate_max = self.rebate_max_new if regime == "new" else self.rebate_max_old
        marginal = self.rebate_marginal_new if regime == "new" else self.rebate_marginal_old
        if income <= limit:
            tax = max(0.0, tax - rebate_max)
        elif marginal:
            tax = min(tax, income - limit)
        return tax

    def _surcharge_rate(self, income, regime):
        rate, threshold = 0.0, 0.0
        for line in sorted((s for s in self.surcharge_ids if s.regime == regime),
                           key=lambda s: s.threshold):
            if income > line.threshold:
                rate, threshold = line.rate, line.threshold
        return rate, threshold

    def _tax_with_surcharge(self, income, regime):
        tax = self._tax_before_surcharge(income, regime)
        rate, threshold = self._surcharge_rate(income, regime)
        surcharge = tax * rate / 100.0
        if rate:
            # Marginal relief: tax + surcharge may exceed the amount payable at the
            # threshold by no more than the income above the threshold.
            at_threshold = sum(self._tax_with_surcharge(threshold, regime)[:2])
            excess = tax + surcharge - at_threshold - (income - threshold)
            if excess > 0:
                surcharge = max(0.0, surcharge - excess)
        return tax, surcharge

    def annual_tax(self, taxable_income, regime):
        """Return (taxable, tax, surcharge, cess, total) for a yearly taxable income."""
        self.ensure_one()
        step = self.round_taxable_to or 1
        taxable = max(0.0, float(rupee(taxable_income / step) * step))
        tax, surcharge = self._tax_with_surcharge(taxable, regime)
        cess = (tax + surcharge) * self.cess_rate / 100.0
        return {
            "taxable": taxable,
            "tax": tax,
            "surcharge": surcharge,
            "cess": cess,
            "total": rupee(tax + surcharge + cess),
        }


class InPayrollTaxSlab(models.Model):
    _name = "in.payroll.tax.slab"
    _description = "India Payroll: Income-tax Slab"
    _order = "regime, lower_limit"

    tax_year_id = fields.Many2one("in.payroll.tax.year", required=True, ondelete="cascade")
    regime = fields.Selection(REGIMES, required=True)
    lower_limit = fields.Float("Income above", required=True)
    rate = fields.Float("Rate (%)", required=True)


class InPayrollTaxSurcharge(models.Model):
    _name = "in.payroll.tax.surcharge"
    _description = "India Payroll: Surcharge Band"
    _order = "regime, threshold"

    tax_year_id = fields.Many2one("in.payroll.tax.year", required=True, ondelete="cascade")
    regime = fields.Selection(REGIMES, required=True)
    threshold = fields.Float("Income above", required=True)
    rate = fields.Float("Surcharge (%)", required=True)
