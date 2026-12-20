# -*- coding: utf-8 -*-
from odoo import api, fields, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    in_uan = fields.Char("UAN", size=12, groups="hr.group_hr_user",
                         help="12-digit Universal Account Number from EPFO.")
    in_pan = fields.Char("PAN", size=10, groups="hr.group_hr_user")
    in_esic_number = fields.Char("ESIC IP number", groups="hr.group_hr_user")
    in_disabled = fields.Boolean("Person with disability", groups="hr.group_hr_user",
                                 help="Uses the higher ESI wage ceiling.")
    in_salary_ids = fields.One2many("in.payroll.salary", "employee_id", "Salary structures",
                                    groups="hr.group_hr_user")
    in_payslip_count = fields.Integer(compute="_compute_in_payslip_count",
                                      groups="hr.group_hr_user")

    def _compute_in_payslip_count(self):
        data = {emp.id: 0 for emp in self}
        for slip in self.env["in.payroll.payslip"].sudo().search([("employee_id", "in", self.ids)]):
            data[slip.employee_id.id] = data.get(slip.employee_id.id, 0) + 1
        for emp in self:
            emp.in_payslip_count = data.get(emp.id, 0)

    def action_in_payslips(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "scidecs_india_payroll.action_in_payroll_payslip")
        action["domain"] = [("employee_id", "=", self.id)]
        return action
