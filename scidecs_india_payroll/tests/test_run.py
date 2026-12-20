# -*- coding: utf-8 -*-
from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import PayrollCase

OCTOBER = date(2026, 10, 1)


@tagged("post_install", "-at_install")
class TestPayrollRun(PayrollCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.asha = cls.make_employee("Asha Rao", dict(basic=20000, hra=8000, special_allowance=7000))
        cls.meena = cls.make_employee("Meena Iyer", dict(basic=15000, hra=6000, special_allowance=4000),
                                      uan="100200300401")

    def confirmed_run(self):
        run = self.run_for(OCTOBER)
        run.action_generate_payslips()
        run.payslip_ids.filtered(lambda s: s.employee_id == self.meena).lop_days = 3
        run.action_confirm()
        return run

    def test_generate_compute_confirm(self):
        run = self.run_for(OCTOBER)
        run.action_generate_payslips()
        self.assertIn(self.asha, run.payslip_ids.mapped("employee_id"))
        self.assertIn(self.meena, run.payslip_ids.mapped("employee_id"))
        run.action_generate_payslips()  # running twice adds nobody twice
        self.assertEqual(len(run.payslip_ids.filtered(lambda s: s.employee_id == self.asha)), 1)
        run.action_confirm()
        self.assertEqual(run.state, "done")
        self.assertTrue(all(s.state == "done" for s in run.payslip_ids))
        with self.assertRaises(UserError):
            run.payslip_ids[0].lop_days = 1

    def test_totals(self):
        run = self.confirmed_run()
        asha = run.payslip_ids.filtered(lambda s: s.employee_id == self.asha)
        meena = run.payslip_ids.filtered(lambda s: s.employee_id == self.meena)
        self.assertEqual(asha.gross + meena.gross, 35000 + 22580)
        totals = run.totals()
        self.assertEqual(totals["gross"], sum(run.payslip_ids.mapped("gross")))
        self.assertEqual(run.total_net, sum(run.payslip_ids.mapped("net_pay")))

    def test_ecr_file(self):
        run = self.confirmed_run()
        lines = run.ecr_content().split("\n")
        ours = [line for line in lines if line.split("#~#")[0] in ("100200300400", "100200300401")]
        self.assertIn("100200300401#~#MEENA IYER#~#22580#~#13548#~#13548#~#13548"
                      "#~#1626#~#1129#~#497#~#3#~#0", ours)
        self.assertIn("100200300400#~#ASHA RAO#~#35000#~#20000#~#20000#~#20000"
                      "#~#2400#~#1666#~#734#~#0#~#0", ours)
        for line in ours:
            self.assertEqual(len(line.split("#~#")), 11)
        action = run.action_export_ecr()
        self.assertEqual(action["type"], "ir.actions.act_url")
        attachment = self.env["ir.attachment"].search(
            [("res_model", "=", "in.payroll.run"), ("res_id", "=", run.id)])
        self.assertEqual(attachment.name, "ECR_2026_10.txt")

    def test_ecr_needs_uan(self):
        self.make_employee("No Uan", dict(basic=12000), uan=False)
        run = self.confirmed_run()
        with self.assertRaises(UserError):
            run.ecr_content()

    def test_reports_render(self):
        run = self.confirmed_run()
        Report = self.env["ir.actions.report"]
        html = Report._render_qweb_html("scidecs_india_payroll.report_salary_register", run.ids)[0]
        self.assertIn(b"Salary register", html)
        self.assertIn(b"22,580", html)
        slip = run.payslip_ids.filtered(lambda s: s.employee_id == self.asha)
        html = Report._render_qweb_html("scidecs_india_payroll.report_payslip", slip.ids)[0]
        self.assertIn(b"Net pay", html)
        self.assertIn(slip.format_inr(slip.net_pay).encode(), html)

    def test_email_payslips(self):
        run = self.confirmed_run()
        before = self.env["mail.mail"].search_count([])
        run.action_send_payslips()
        slips = run.payslip_ids.filtered(lambda s: s.employee_id.work_email)
        self.assertTrue(all(slips.mapped("sent")))
        mails = self.env["mail.mail"].search([], order="id desc", limit=len(slips))
        self.assertEqual(self.env["mail.mail"].search_count([]) - before, len(slips))
        self.assertTrue(all(m.attachment_ids for m in mails))

    def test_draft_order(self):
        sept = self.run_for(date(2026, 9, 1))
        sept.action_generate_payslips()
        october = self.run_for(OCTOBER)
        october.action_generate_payslips()
        with self.assertRaises(UserError):
            october.action_confirm()  # September is still draft
        sept.action_confirm()
        october.action_confirm()
        with self.assertRaises(UserError):
            sept.action_draft()       # October is confirmed after it
        october.action_draft()
        sept.action_draft()
        self.assertEqual(sept.state, "draft")

    def test_run_starts_on_first_day(self):
        with self.assertRaises(ValidationError):
            self.env["in.payroll.run"].create({"company_id": self.company.id,
                                               "date_from": date(2026, 10, 5)})

    def test_rate_lookup(self):
        Rate = self.env["in.payroll.statutory.rate"]
        self.assertEqual(Rate.rate_for(date(2026, 8, 31)).pf_wage_ceiling, 15000)
        self.assertEqual(Rate.rate_for(date(2026, 9, 30)).pf_wage_ceiling, 25000)
        self.assertFalse(Rate.rate_for(date(2025, 6, 30)).apply_wage_rule)

    def test_inr_format(self):
        slip = self.env["in.payroll.payslip"]
        self.assertEqual(slip.format_inr(1234567), "12,34,567")
        self.assertEqual(slip.format_inr(999), "999")
        self.assertEqual(slip.format_inr(100000), "1,00,000")

    def test_payroll_officer_can_run_payroll(self):
        """A user with only the India Payroll / Officer group runs a full month."""
        groups_field = "group_ids" if "group_ids" in self.env["res.users"]._fields else "groups_id"
        officer = self.env["res.users"].create({
            "name": "Payroll Officer",
            "login": "payroll.officer@example.com",
            groups_field: [(6, 0, [self.env.ref("base.group_user").id,
                                   self.env.ref("scidecs_india_payroll.group_in_payroll_user").id])],
        })
        run = self.env["in.payroll.run"].with_user(officer).create(
            {"company_id": self.company.id, "date_from": OCTOBER})
        run.action_generate_payslips()
        run.action_confirm()
        self.assertEqual(run.state, "done")
        self.assertTrue(run.ecr_content())
        # Officers read the statutory tables but cannot change them.
        rate = self.env["in.payroll.statutory.rate"].with_user(officer).search([], limit=1)
        self.assertTrue(rate.pf_wage_ceiling)
        with self.assertRaises(AccessError):
            rate.pf_wage_ceiling = 1
