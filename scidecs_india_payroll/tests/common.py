# -*- coding: utf-8 -*-
from datetime import date

from odoo.tests.common import TransactionCase

from ..models.compat import gender_field_name


class PayrollCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.mh = cls.env.ref("base.state_in_mh")
        cls.ka = cls.env.ref("base.state_in_ka")
        cls.gender_field = gender_field_name(cls.env)
        cls.tax_2026 = cls.env.ref("scidecs_india_payroll.tax_year_2026")

    @classmethod
    def make_employee(cls, name, salary, state=None, gender="male", birthday=date(1990, 1, 1),
                      uan="100200300400", date_from=date(2026, 4, 1), **salary_extra):
        employee = cls.env["hr.employee"].create({
            "name": name,
            "company_id": cls.company.id,
            "birthday": birthday,
            cls.gender_field: gender,
            "in_uan": uan,
            "work_email": "%s@example.com" % name.lower().replace(" ", "."),
        })
        vals = dict(employee_id=employee.id, date_from=date_from,
                    pt_state_id=(state or cls.mh).id, **salary)
        vals.update(salary_extra)
        cls.env["in.payroll.salary"].create(vals)
        return employee

    def run_for(self, month):
        Run = self.env["in.payroll.run"]
        run = Run.search([("company_id", "=", self.company.id), ("date_from", "=", month)])
        return run or Run.create({"company_id": self.company.id, "date_from": month})

    def slip(self, employee, month, lop=0.0, confirm=False):
        run = self.run_for(month)
        slip = run.payslip_ids.filtered(lambda s: s.employee_id == employee) or \
            self.env["in.payroll.payslip"].create({"run_id": run.id, "employee_id": employee.id})
        slip.lop_days = lop
        slip.action_compute()
        if confirm:
            run.action_confirm()
        return slip
