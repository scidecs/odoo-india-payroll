# -*- coding: utf-8 -*-
import calendar
from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .compat import employee_gender, sql_constraints
from .salary import EARNING_FIELDS
from .statutory_rate import rupee, rupee_up
from .tax_year import REGIMES

MONEY_FIELDS = (
    "basic", "da", "hra", "conveyance", "special_allowance", "other_allowance", "gross",
    "statutory_wages", "pf_wages", "eps_wages", "edli_wages", "epf_employee", "eps_employer",
    "epf_employer", "edli_employer", "pf_admin", "esi_wages", "esi_employee", "esi_employer",
    "professional_tax", "tds", "total_deductions", "net_pay", "employer_cost",
    "projected_income", "taxable_income", "annual_tax",
)


def _age_on(birthday, on_date):
    if not birthday:
        return 0
    return on_date.year - birthday.year - ((on_date.month, on_date.day) < (birthday.month, birthday.day))


def format_inr(amount):
    """Indian digit grouping without decimals: 12,34,567."""
    value = int(rupee(amount))
    sign = "-" if value < 0 else ""
    digits = str(abs(value))
    if len(digits) <= 3:
        return sign + digits
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return sign + ",".join(groups + [tail])


class InPayrollPayslip(models.Model):
    _name = "in.payroll.payslip"
    _description = "India Payroll: Payslip"
    _inherit = ["mail.thread"]
    _order = "date_from desc, employee_id"

    name = fields.Char(compute="_compute_name", store=True)
    run_id = fields.Many2one("in.payroll.run", "Payroll run", required=True, ondelete="cascade",
                             index=True)
    employee_id = fields.Many2one("hr.employee", required=True, index=True)
    company_id = fields.Many2one("res.company", related="run_id.company_id", store=True)
    currency_id = fields.Many2one("res.currency", related="company_id.currency_id")
    salary_id = fields.Many2one("in.payroll.salary", "Salary structure", readonly=True)
    date_from = fields.Date(related="run_id.date_from", store=True)
    date_to = fields.Date(related="run_id.date_to", store=True)
    state = fields.Selection([("draft", "Draft"), ("done", "Confirmed")], default="draft",
                             required=True, tracking=True)
    sent = fields.Boolean("Emailed", readonly=True, copy=False)

    days_in_month = fields.Integer(readonly=True)
    lop_days = fields.Float("Loss-of-pay days", tracking=True,
                            help="Unpaid days in the month. Reported as NCP days in the ECR file.")
    paid_days = fields.Float(compute="_compute_paid_days", store=True)

    # Earnings for the month (after loss-of-pay proration)
    basic = fields.Monetary(readonly=True)
    da = fields.Monetary("DA", readonly=True)
    hra = fields.Monetary("HRA", readonly=True)
    conveyance = fields.Monetary(readonly=True)
    special_allowance = fields.Monetary(readonly=True)
    other_allowance = fields.Monetary(readonly=True)
    gross = fields.Monetary(readonly=True)
    statutory_wages = fields.Monetary(readonly=True, help="Wages under the Code definition.")

    # Provident fund
    pf_wages = fields.Monetary("EPF wages", readonly=True)
    eps_wages = fields.Monetary("EPS wages", readonly=True)
    edli_wages = fields.Monetary("EDLI wages", readonly=True)
    epf_employee = fields.Monetary("Employee EPF", readonly=True)
    eps_employer = fields.Monetary("Employer EPS", readonly=True)
    epf_employer = fields.Monetary("Employer EPF", readonly=True,
                                   help="Employer PF minus EPS (the ECR 'EPF difference').")
    edli_employer = fields.Monetary("EDLI", readonly=True)
    pf_admin = fields.Monetary("PF admin charges", readonly=True)

    # ESI
    esi_covered = fields.Boolean("ESI covered", readonly=True)
    esi_wages = fields.Monetary("ESI wages", readonly=True)
    esi_employee = fields.Monetary("Employee ESI", readonly=True)
    esi_employer = fields.Monetary("Employer ESI", readonly=True)

    professional_tax = fields.Monetary(readonly=True)

    # TDS
    tax_regime = fields.Selection(REGIMES, readonly=True)
    projected_income = fields.Monetary("Projected yearly salary", readonly=True)
    taxable_income = fields.Monetary("Projected taxable income", readonly=True)
    annual_tax = fields.Monetary("Projected yearly tax", readonly=True)
    tds = fields.Monetary("TDS", readonly=True)

    total_deductions = fields.Monetary(readonly=True)
    net_pay = fields.Monetary(readonly=True)
    employer_cost = fields.Monetary("Cost to company", readonly=True)

    sql_constraints(locals(), ("run_employee_unique", "unique(run_id, employee_id)",
                               "An employee can appear only once in a payroll run."))

    @api.depends("employee_id", "date_from")
    def _compute_name(self):
        for slip in self:
            period = slip.date_from.strftime("%B %Y") if slip.date_from else ""
            slip.name = _("Payslip %(employee)s %(period)s",
                          employee=slip.employee_id.name or "", period=period)

    @api.depends("days_in_month", "lop_days")
    def _compute_paid_days(self):
        for slip in self:
            slip.paid_days = max(0.0, (slip.days_in_month or 0) - (slip.lop_days or 0.0))

    @api.constrains("lop_days", "days_in_month")
    def _check_lop(self):
        for slip in self:
            if slip.lop_days < 0 or (slip.days_in_month and slip.lop_days > slip.days_in_month):
                raise ValidationError(_("Loss-of-pay days must be between 0 and the days in the month."))

    def write(self, vals):
        if any(slip.state == "done" for slip in self) and set(vals) & {"lop_days"}:
            raise UserError(_("Reset the payroll run to draft before changing a confirmed payslip."))
        return super().write(vals)

    def format_inr(self, amount):
        return format_inr(amount)

    # ------------------------------------------------------------------ helpers
    def _previous_slips(self, date_from, date_to=None):
        """Confirmed payslips of this employee from ``date_from`` up to before this month."""
        self.ensure_one()
        domain = [("employee_id", "=", self.employee_id.id), ("state", "=", "done"),
                  ("date_from", ">=", date_from), ("date_from", "<", self.date_from),
                  ("id", "!=", self.id)]
        return self.search(domain)

    def _month_amounts(self, salary, rate, factor, on_date):
        """Earnings, PF and ESI for one month at a given proration factor."""
        earned = {name: rupee(salary[name] * factor) for name in EARNING_FIELDS}
        gross = sum(earned.values())
        basic_da = earned["basic"] + earned["da"]
        wages = rate.statutory_wages(basic_da, gross)
        result = dict(earned, gross=gross, statutory_wages=wages)

        # Provident fund
        pf = dict.fromkeys(("pf_wages", "eps_wages", "edli_wages", "epf_employee",
                            "eps_employer", "epf_employer", "edli_employer", "pf_admin"), 0.0)
        if salary.pf_mode != "none" and wages > 0:
            capped = min(wages, rate.pf_wage_ceiling)
            pf_wages = wages if salary.pf_mode == "actual" else capped
            age = _age_on(self.employee_id.sudo().birthday, on_date)
            eps_wages = capped if not (rate.eps_age_limit and age >= rate.eps_age_limit) else 0.0
            employer_total = rupee(pf_wages * rate.pf_employer_rate / 100.0)
            eps = rupee(eps_wages * rate.eps_rate / 100.0)
            pf.update(
                pf_wages=pf_wages,
                eps_wages=eps_wages,
                edli_wages=capped,
                epf_employee=rupee(pf_wages * rate.pf_employee_rate / 100.0),
                eps_employer=eps,
                epf_employer=employer_total - eps,
                edli_employer=rupee(capped * rate.edli_rate / 100.0),
                pf_admin=rupee(pf_wages * rate.pf_admin_rate / 100.0),
            )
        result.update(pf)
        return result

    def _esi_covered(self, salary, rate, full_month):
        """Covered if this month's full-rate wages are within the ceiling, or the
        employee was covered earlier in the same contribution period (Apr-Sep, Oct-Mar)."""
        if salary.esi_mode == "exempt":
            return False
        base = full_month["statutory_wages"] if rate.esi_wage_base == "code" else full_month["gross"]
        ceiling = (rate.esi_wage_ceiling_disabled if self.employee_id.sudo().in_disabled
                   else rate.esi_wage_ceiling)
        if base <= ceiling:
            return True
        start_month = 4 if self.date_from.month in range(4, 10) else 10
        start_year = self.date_from.year if self.date_from.month >= start_month else self.date_from.year - 1
        period_start = date(start_year, start_month, 1)
        return bool(self._previous_slips(period_start).filtered("esi_covered"))

    def _pt_for_month(self, salary, gross, month_date):
        return self.env["in.payroll.pt.slab"].amount_for(
            salary.pt_state_id, gross, month_date, employee_gender(self.employee_id))

    def _compute_tds(self, salary, rate, current, full_month):
        """Monthly TDS: (projected yearly tax - TDS already deducted) / months left."""
        year = self.env["in.payroll.tax.year"].year_for(self.date_to)
        declaration = self.env["in.payroll.tax.declaration"].search(
            [("employee_id", "=", self.employee_id.id), ("tax_year_id", "=", year.id)], limit=1)
        regime = declaration.regime or "new"
        previous = self._previous_slips(year.date_from)

        months_left = ((year.date_to.year - self.date_from.year) * 12
                       + year.date_to.month - self.date_from.month + 1)
        future = months_left - 1

        def projected(key):
            return (sum(previous.mapped(key)) + current[key] + full_month[key] * future)

        gross = projected("gross") + declaration.previous_income
        taxable = gross
        if regime == "new":
            taxable -= year.std_deduction_new
        else:
            future_pt = sum(
                self._pt_for_month(salary, full_month["gross"],
                                   self.date_from + relativedelta(months=offset))
                for offset in range(1, future + 1))
            pt = (sum(previous.mapped("professional_tax")) + current["professional_tax"]
                  + future_pt + declaration.previous_pt)
            basic_da = projected("basic") + projected("da")
            hra_received = projected("hra")
            hra_exempt = 0.0
            if declaration.rent_monthly and hra_received:
                percent = year.hra_metro_percent if declaration.metro else year.hra_other_percent
                hra_exempt = max(0.0, min(hra_received,
                                          declaration.rent_monthly * 12 - basic_da * 0.10,
                                          basic_da * percent / 100.0))
            epf = projected("epf_employee") + declaration.previous_epf
            chapter_via = (min(declaration.sec_80c + epf, year.limit_80c)
                           + min(declaration.sec_80ccd1b, year.limit_80ccd1b)
                           + declaration.sec_80d + declaration.other_deductions)
            taxable -= (year.std_deduction_old + pt + hra_exempt + chapter_via
                        + min(declaration.home_loan_interest, year.limit_home_loan))
        result = year.annual_tax(taxable, regime)
        deducted = sum(previous.mapped("tds")) + declaration.previous_tds
        monthly = max(0.0, rupee((result["total"] - deducted) / months_left)) if months_left else 0.0
        return {
            "tax_regime": regime,
            "projected_income": gross,
            "taxable_income": result["taxable"],
            "annual_tax": result["total"],
            "tds": monthly,
        }

    # ------------------------------------------------------------------ compute
    def action_compute(self):
        for slip in self:
            if slip.state == "done":
                raise UserError(_("%s is confirmed; reset the run to draft first.", slip.name))
            slip._compute_slip()
        return True

    def _compute_slip(self):
        self.ensure_one()
        start, end = self.date_from, self.date_to
        salary = self.env["in.payroll.salary"].salary_for(self.employee_id, end)
        if not salary:
            raise UserError(_("%s has no salary structure effective on %s.",
                              self.employee_id.name, end))
        rate = self.env["in.payroll.statutory.rate"].rate_for(end)
        days = calendar.monthrange(start.year, start.month)[1]
        paid = max(0.0, days - (self.lop_days or 0.0))
        factor = paid / days if days else 0.0

        full_month = self._month_amounts(salary, rate, 1.0, end)
        current = self._month_amounts(salary, rate, factor, end)

        covered = self._esi_covered(salary, rate, full_month)
        esi = {"esi_covered": covered, "esi_wages": 0.0, "esi_employee": 0.0, "esi_employer": 0.0}
        if covered and paid:
            base = current["statutory_wages"] if rate.esi_wage_base == "code" else current["gross"]
            waived = (base / paid) <= rate.esi_daily_wage_exempt
            esi.update(
                esi_wages=base,
                esi_employee=0.0 if waived else rupee_up(base * rate.esi_employee_rate / 100.0),
                esi_employer=rupee_up(base * rate.esi_employer_rate / 100.0),
            )
        current.update(esi)
        current["professional_tax"] = self._pt_for_month(salary, current["gross"], start) if paid else 0.0
        full_month["professional_tax"] = 0.0  # future months are projected month by month

        current.update(self._compute_tds(salary, rate, current, full_month))

        deductions = (current["epf_employee"] + current["esi_employee"]
                      + current["professional_tax"] + current["tds"])
        current.update(
            total_deductions=deductions,
            net_pay=current["gross"] - deductions,
            employer_cost=(current["gross"] + current["eps_employer"] + current["epf_employer"]
                           + current["edli_employer"] + current["pf_admin"]
                           + current["esi_employer"]),
            days_in_month=days,
            salary_id=salary.id,
        )
        self.write(current)

    def action_send_email(self):
        template = self.env.ref("scidecs_india_payroll.mail_template_payslip")
        missing = self.filtered(lambda s: not s.employee_id.work_email)
        if missing and len(self) == 1:
            raise UserError(_("%s has no work email.", missing.employee_id.name))
        for slip in self - missing:
            template.send_mail(slip.id)
            slip.sent = True
        return True

    # ------------------------------------------------------------------ ECR
    def _ecr_line(self):
        self.ensure_one()
        employee = self.employee_id.sudo()
        name = " ".join((employee.name or "").replace("#~#", " ").split()).upper()
        values = [
            employee.in_uan or "",
            name,
            self.gross, self.pf_wages, self.eps_wages, self.edli_wages,
            self.epf_employee, self.eps_employer, self.epf_employer,
            int(rupee(self.lop_days)),
            0,
        ]
        return "#~#".join(v if isinstance(v, str) else str(int(rupee(v))) for v in values)
