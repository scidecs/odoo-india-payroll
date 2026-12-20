# -*- coding: utf-8 -*-
import re

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .compat import sql_constraints

TOTAL_FIELDS = ("gross", "epf_employee", "eps_employer", "epf_employer", "edli_employer",
                "pf_admin", "esi_employee", "esi_employer", "professional_tax", "tds",
                "total_deductions", "net_pay", "employer_cost")


class InPayrollRun(models.Model):
    """One month's payroll for one company."""

    _name = "in.payroll.run"
    _description = "India Payroll: Payroll Run"
    _inherit = ["mail.thread"]
    _order = "date_from desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one("res.currency", related="company_id.currency_id")
    date_from = fields.Date("Month", required=True,
                            default=lambda self: fields.Date.today().replace(day=1))
    date_to = fields.Date(compute="_compute_date_to", store=True)
    state = fields.Selection([("draft", "Draft"), ("done", "Confirmed")], default="draft",
                             required=True, tracking=True)
    payslip_ids = fields.One2many("in.payroll.payslip", "run_id", "Payslips")
    payslip_count = fields.Integer(compute="_compute_totals")
    pf_establishment = fields.Char("EPFO establishment code",
                                   help="Shown on the salary register; not part of the ECR file.")

    total_gross = fields.Monetary(compute="_compute_totals")
    total_net = fields.Monetary(compute="_compute_totals")
    total_epf = fields.Monetary("Total PF (employee + employer)", compute="_compute_totals")
    total_esi = fields.Monetary("Total ESI", compute="_compute_totals")
    total_pt = fields.Monetary("Total professional tax", compute="_compute_totals")
    total_tds = fields.Monetary("Total TDS", compute="_compute_totals")
    total_cost = fields.Monetary("Total cost to company", compute="_compute_totals")

    sql_constraints(locals(), ("company_month_unique", "unique(company_id, date_from)",
                               "There is already a payroll run for this company and month."))

    @api.depends("date_from")
    def _compute_name(self):
        for run in self:
            run.name = _("Payroll %s", run.date_from.strftime("%B %Y")) if run.date_from else _("Payroll")

    @api.depends("date_from")
    def _compute_date_to(self):
        for run in self:
            run.date_to = run.date_from and (run.date_from + relativedelta(day=31))

    @api.depends("payslip_ids.gross", "payslip_ids.net_pay", "payslip_ids.employer_cost")
    def _compute_totals(self):
        for run in self:
            slips = run.payslip_ids
            run.payslip_count = len(slips)
            run.total_gross = sum(slips.mapped("gross"))
            run.total_net = sum(slips.mapped("net_pay"))
            run.total_epf = sum(slips.mapped("epf_employee")) + sum(slips.mapped("eps_employer")) \
                + sum(slips.mapped("epf_employer"))
            run.total_esi = sum(slips.mapped("esi_employee")) + sum(slips.mapped("esi_employer"))
            run.total_pt = sum(slips.mapped("professional_tax"))
            run.total_tds = sum(slips.mapped("tds"))
            run.total_cost = sum(slips.mapped("employer_cost"))

    @api.constrains("date_from")
    def _check_first_day(self):
        for run in self:
            if run.date_from and run.date_from.day != 1:
                raise ValidationError(_("A payroll run starts on the first day of a month."))

    @api.onchange("date_from")
    def _onchange_date_from(self):
        if self.date_from and self.date_from.day != 1:
            self.date_from = self.date_from.replace(day=1)

    def totals(self):
        """Column totals for the salary register."""
        self.ensure_one()
        return {key: sum(self.payslip_ids.mapped(key)) for key in TOTAL_FIELDS}

    # ------------------------------------------------------------------ workflow
    def _check_draft(self):
        for run in self:
            if run.state != "draft":
                raise UserError(_("%s is confirmed. Reset it to draft first.", run.name))

    def action_generate_payslips(self):
        """Add a draft payslip for every employee with a salary structure on the month end."""
        self._check_draft()
        Salary = self.env["in.payroll.salary"]
        for run in self:
            salaries = Salary.search([("company_id", "=", run.company_id.id),
                                      ("date_from", "<=", run.date_to)])
            existing = run.payslip_ids.mapped("employee_id")
            employees = salaries.mapped("employee_id").filtered(
                lambda emp: emp.active and emp not in existing)
            for employee in employees:
                self.env["in.payroll.payslip"].create({"run_id": run.id, "employee_id": employee.id})
        return True

    def action_compute(self):
        self._check_draft()
        # Earlier months first so TDS and ESI history is complete.
        self.mapped("payslip_ids").sorted("date_from").action_compute()
        return True

    def action_confirm(self):
        self._check_draft()
        for run in self.sorted("date_from"):
            if not run.payslip_ids:
                raise UserError(_("%s has no payslips.", run.name))
            earlier = self.search([("company_id", "=", run.company_id.id), ("state", "=", "draft"),
                                   ("date_from", "<", run.date_from), ("id", "not in", self.ids)],
                                  limit=1)
            if earlier:
                raise UserError(_("Confirm %s first: TDS and ESI build on earlier months.",
                                  earlier.name))
            run.payslip_ids.action_compute()
            run.payslip_ids.write({"state": "done"})
            run.state = "done"
        return True

    def action_draft(self):
        for run in self:
            later = self.search([("company_id", "=", run.company_id.id), ("state", "=", "done"),
                                 ("date_from", ">", run.date_from)], limit=1)
            if later:
                raise UserError(_("Reset %s to draft first.", later.name))
            run.payslip_ids.write({"state": "draft"})
            run.state = "draft"
        return True

    def action_send_payslips(self):
        for run in self:
            if run.state != "done":
                raise UserError(_("Confirm %s before emailing payslips.", run.name))
            run.payslip_ids.filtered(lambda s: s.employee_id.work_email).action_send_email()
        return True

    def action_view_payslips(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "scidecs_india_payroll.action_in_payroll_payslip")
        action["domain"] = [("run_id", "=", self.id)]
        action["context"] = {"default_run_id": self.id}
        return action

    # ------------------------------------------------------------------ ECR
    def ecr_content(self):
        """EPFO ECR text: one line per PF member, fields joined by ``#~#``."""
        self.ensure_one()
        slips = self.payslip_ids.filtered(lambda s: s.pf_wages > 0).sorted(
            lambda s: s.employee_id.name or "")
        bad = slips.filtered(lambda s: not re.fullmatch(r"\d{12}", s.employee_id.sudo().in_uan or ""))
        if bad:
            raise UserError(_("These PF members need a 12-digit UAN before the ECR file can be made:\n%s",
                              "\n".join(bad.mapped("employee_id.name"))))
        return "\n".join(slip._ecr_line() for slip in slips)

    def action_export_ecr(self):
        self.ensure_one()
        if self.state != "done":
            raise UserError(_("Confirm the payroll run before exporting the ECR file."))
        content = self.ecr_content()
        if not content:
            raise UserError(_("No PF members in this payroll run."))
        filename = "ECR_%s.txt" % self.date_from.strftime("%Y_%m")
        attachment = self.env["ir.attachment"].create({
            "name": filename,
            "raw": content.encode("utf-8"),
            "mimetype": "text/plain",
            "res_model": self._name,
            "res_id": self.id,
        })
        return {
            "type": "ir.actions.act_url",
            "url": "/web/content/%s?download=true" % attachment.id,
            "target": "self",
        }
