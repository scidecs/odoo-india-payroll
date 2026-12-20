# -*- coding: utf-8 -*-
from datetime import date

from odoo.tests import tagged

from .common import PayrollCase

APRIL = date(2026, 4, 1)
OCTOBER = date(2026, 10, 1)


@tagged("post_install", "-at_install")
class TestPayslip(PayrollCase):
    """Worked salary examples. Every expected figure is computed by hand in the comments."""

    def test_example_1_mumbai_april_ceiling_15000(self):
        # Basic 20,000 + HRA 8,000 + special 7,000 = gross 35,000, Maharashtra, man, April 2026.
        # Wages = max(Basic 20,000, 50% of 35,000) = 20,000. PF ceiling 15,000 (before 17 Sep 2026).
        emp = self.make_employee("Asha Rao", dict(basic=20000, hra=8000, special_allowance=7000))
        slip = self.slip(emp, APRIL)
        self.assertEqual(slip.days_in_month, 30)
        self.assertEqual(slip.gross, 35000)
        self.assertEqual(slip.statutory_wages, 20000)
        self.assertEqual(slip.pf_wages, 15000)
        self.assertEqual(slip.epf_employee, 1800)      # 12% of 15,000
        self.assertEqual(slip.eps_employer, 1250)      # 8.33% of 15,000 = 1,249.50 -> 1,250
        self.assertEqual(slip.epf_employer, 550)       # 1,800 - 1,250
        self.assertEqual(slip.edli_employer, 75)       # 0.5%
        self.assertEqual(slip.pf_admin, 75)            # 0.5%
        # ESI on Code wages: 20,000 <= 21,000, so covered. 0.75% = 150, 3.25% = 650.
        self.assertTrue(slip.esi_covered)
        self.assertEqual(slip.esi_employee, 150)
        self.assertEqual(slip.esi_employer, 650)
        self.assertEqual(slip.professional_tax, 200)   # Maharashtra, men above 10,000
        # New regime: 4,20,000 - 75,000 = 3,45,000 -> no tax.
        self.assertEqual(slip.tds, 0)
        self.assertEqual(slip.net_pay, 35000 - 1800 - 150 - 200)
        self.assertEqual(slip.employer_cost, 35000 + 1800 + 75 + 75 + 650)

    def test_example_1b_same_salary_october_ceiling_25000(self):
        # From 17 Sep 2026 the ceiling is 25,000: PF on the full 20,000 wages.
        emp = self.make_employee("Asha Rao", dict(basic=20000, hra=8000, special_allowance=7000))
        slip = self.slip(emp, OCTOBER)
        self.assertEqual(slip.pf_wages, 20000)
        self.assertEqual(slip.epf_employee, 2400)
        self.assertEqual(slip.eps_employer, 1666)      # 8.33% of 20,000
        self.assertEqual(slip.epf_employer, 734)
        self.assertEqual(slip.edli_employer, 100)

    def test_example_2_bengaluru_new_regime_tds(self):
        # Basic 60,000 + HRA 24,000 + special 41,000 = 1,25,000 a month, Karnataka, April.
        # Yearly 15,00,000 - 75,000 = 14,25,000. Tax 20,000 + 40,000 + 33,750 = 93,750 + 3,750 cess
        # = 97,500. TDS = 97,500 / 12 = 8,125.
        emp = self.make_employee("Ravi Kumar", dict(basic=60000, hra=24000, special_allowance=41000),
                                 state=self.ka)
        slip = self.slip(emp, APRIL)
        self.assertEqual(slip.tax_regime, "new")
        self.assertEqual(slip.taxable_income, 1425000)
        self.assertEqual(slip.annual_tax, 97500)
        self.assertEqual(slip.tds, 8125)
        self.assertEqual(slip.epf_employee, 1800)
        self.assertFalse(slip.esi_covered)             # wages 62,500 > 21,000
        self.assertEqual(slip.professional_tax, 200)
        self.assertEqual(slip.net_pay, 125000 - 1800 - 200 - 8125)

    def test_example_3_bengaluru_old_regime_with_declarations(self):
        # Same salary, old regime. Rent 30,000/month in a metro, 80C 1,50,000, 80D 25,000.
        # HRA exempt = min(2,88,000 received; 3,60,000 - 72,000; 50% of 7,20,000) = 2,88,000.
        # PT for the year in Karnataka = 11 x 200 + 300 (February) = 2,500.
        # Taxable = 15,00,000 - 50,000 - 2,500 - 2,88,000 - 1,50,000 - 25,000 = 9,84,500.
        # Tax = 12,500 + 20% x 4,84,500 = 1,09,400 + 4,376 cess = 1,13,776. TDS = 1,13,776/12 = 9,481.
        emp = self.make_employee("Ravi Kumar", dict(basic=60000, hra=24000, special_allowance=41000),
                                 state=self.ka)
        self.env["in.payroll.tax.declaration"].create({
            "employee_id": emp.id, "tax_year_id": self.tax_2026.id, "regime": "old",
            "rent_monthly": 30000, "metro": True, "sec_80c": 150000, "sec_80d": 25000,
        })
        slip = self.slip(emp, APRIL)
        self.assertEqual(slip.tax_regime, "old")
        self.assertEqual(slip.taxable_income, 984500)
        self.assertEqual(slip.annual_tax, 113776)
        self.assertEqual(slip.tds, 9481)

    def test_example_4_loss_of_pay(self):
        # Basic 15,000 + HRA 6,000 + special 4,000 = 25,000; October (31 days), 3 LOP days.
        # Factor 28/31: Basic 13,548.39 -> 13,548, HRA 5,419.35 -> 5,419, special 3,612.90 -> 3,613.
        emp = self.make_employee("Meena Iyer", dict(basic=15000, hra=6000, special_allowance=4000))
        slip = self.slip(emp, OCTOBER, lop=3)
        self.assertEqual(slip.paid_days, 28)
        self.assertEqual((slip.basic, slip.hra, slip.special_allowance), (13548, 5419, 3613))
        self.assertEqual(slip.gross, 22580)
        self.assertEqual(slip.pf_wages, 13548)
        self.assertEqual(slip.epf_employee, 1626)      # 1,625.76
        self.assertEqual(slip.eps_employer, 1129)      # 1,128.55
        self.assertEqual(slip.epf_employer, 497)
        self.assertEqual(slip.edli_employer, 68)       # 67.74
        # ESI: full-month wages 15,000 <= 21,000; on 13,548: 101.61 -> 102 and 440.31 -> 441
        # (ESI rounds up to the next rupee).
        self.assertEqual(slip.esi_employee, 102)
        self.assertEqual(slip.esi_employer, 441)
        self.assertEqual(slip.professional_tax, 200)
        self.assertEqual(slip.net_pay, 22580 - 1626 - 102 - 200)
        self.assertEqual(slip._ecr_line(),
                         "100200300400#~#MEENA IYER#~#22580#~#13548#~#13548#~#13548"
                         "#~#1626#~#1129#~#497#~#3#~#0")

    def test_example_5_no_eps_from_age_58(self):
        # Born 1 Jan 1968: 58 in April 2026. The whole employer 12% goes to EPF.
        emp = self.make_employee("Old Timer", dict(basic=15000, hra=5000), birthday=date(1968, 1, 1))
        slip = self.slip(emp, APRIL)
        self.assertEqual(slip.eps_wages, 0)
        self.assertEqual(slip.eps_employer, 0)
        self.assertEqual(slip.epf_employer, 1800)
        self.assertEqual(slip.edli_wages, 15000)

    def test_example_6_fifty_percent_wage_rule(self):
        # Basic 10,000 of gross 40,000: exclusions 30,000 exceed 50% (20,000) by 10,000,
        # so statutory wages = 10,000 + 10,000 = 20,000 (October: PF ceiling 25,000).
        emp = self.make_employee("Low Basic", dict(basic=10000, hra=15000, special_allowance=15000))
        slip = self.slip(emp, OCTOBER)
        self.assertEqual(slip.statutory_wages, 20000)
        self.assertEqual(slip.pf_wages, 20000)
        self.assertEqual(slip.epf_employee, 2400)

    def test_example_7_pf_actual_wages(self):
        # PF on actual wages 30,000 (ceiling 25,000): EE and ER 12% of 30,000 = 3,600,
        # EPS capped at 25,000 -> 2,083 (2,082.50), EDLI on 25,000 = 125.
        emp = self.make_employee("Full PF", dict(basic=30000, hra=12000), pf_mode="actual")
        slip = self.slip(emp, OCTOBER)
        self.assertEqual(slip.pf_wages, 30000)
        self.assertEqual(slip.epf_employee, 3600)
        self.assertEqual(slip.eps_employer, 2083)
        self.assertEqual(slip.epf_employer, 1517)
        self.assertEqual(slip.edli_employer, 125)

    def test_example_8_not_a_pf_member(self):
        emp = self.make_employee("No PF", dict(basic=40000), pf_mode="none")
        slip = self.slip(emp, OCTOBER)
        self.assertEqual(slip.pf_wages, 0)
        self.assertEqual(slip.epf_employee, 0)

    def test_professional_tax_rules(self):
        woman = self.make_employee("Priya", dict(basic=20000), gender="female")
        man = self.make_employee("Amit", dict(basic=9000))
        # Maharashtra women are exempt up to 25,000; men 7,501-10,000 pay 175.
        self.assertEqual(self.slip(woman, OCTOBER).professional_tax, 0)
        self.assertEqual(self.slip(man, OCTOBER).professional_tax, 175)
        # February: 300 above 10,000 for men in Maharashtra.
        big = self.make_employee("Rahul", dict(basic=30000))
        self.assertEqual(self.slip(big, date(2027, 2, 1)).professional_tax, 300)

    def test_esi_continues_for_the_contribution_period(self):
        # Covered in April at 18,000; raised to 24,000 from May. Still covered until
        # September (Apr-Sep period); not covered in October.
        emp = self.make_employee("Ramesh", dict(basic=18000))
        self.env["in.payroll.salary"].create({"employee_id": emp.id, "date_from": date(2026, 5, 1),
                                              "basic": 24000, "pt_state_id": self.mh.id})
        april = self.slip(emp, APRIL, confirm=True)
        self.assertTrue(april.esi_covered)
        may = self.slip(emp, date(2026, 5, 1), confirm=True)
        self.assertTrue(may.esi_covered)
        self.assertEqual(may.esi_employee, 180)        # 0.75% of 24,000
        for month in range(6, 10):
            self.slip(emp, date(2026, month, 1), confirm=True)
        october = self.slip(emp, OCTOBER)
        self.assertFalse(october.esi_covered)
        self.assertEqual(october.esi_employee, 0)

    def test_esi_low_wage_waiver(self):
        # 5,000 a month over 30 days = 166.67 a day <= 176: no employee share, employer pays 163.
        emp = self.make_employee("Apprentice", dict(basic=5000))
        slip = self.slip(emp, APRIL)
        self.assertEqual(slip.esi_employee, 0)
        self.assertEqual(slip.esi_employer, 163)       # 162.50 rounded up

    def test_tds_spreads_over_remaining_months(self):
        # Ravi joins Odoo payroll in April. After April (8,125 deducted), a raise to 1,50,000 from
        # May: yearly 1,25,000 + 11 x 1,50,000 = 17,75,000; taxable 17,00,000;
        # tax 20,000 + 40,000 + 60,000 + 20,000 = 1,40,000 + 5,600 cess = 1,45,600.
        # May TDS = (1,45,600 - 8,125) / 11 = 12,497.73 -> 12,498.
        emp = self.make_employee("Ravi Kumar", dict(basic=60000, hra=24000, special_allowance=41000),
                                 state=self.ka)
        self.slip(emp, APRIL, confirm=True)
        self.env["in.payroll.salary"].create({
            "employee_id": emp.id, "date_from": date(2026, 5, 1), "basic": 70000, "hra": 28000,
            "special_allowance": 52000, "pt_state_id": self.ka.id})
        may = self.slip(emp, date(2026, 5, 1))
        self.assertEqual(may.projected_income, 1775000)
        self.assertEqual(may.annual_tax, 145600)
        self.assertEqual(may.tds, 12498)

    def test_previous_employer_income(self):
        # Joins in October with 6,00,000 salary and 20,000 TDS from a previous employer.
        # Projection: 6,00,000 + 6 x 1,25,000 = 13,50,000; taxable 12,75,000;
        # tax 60,000 + 11,250 = 71,250, marginal relief caps it at 75,000 -> 71,250; cess 2,850
        # -> 74,100. October TDS = (74,100 - 20,000) / 6 = 9,016.67 -> 9,017.
        emp = self.make_employee("Lateral Hire", dict(basic=60000, hra=24000, special_allowance=41000),
                                 state=self.ka, date_from=OCTOBER)
        self.env["in.payroll.tax.declaration"].create({
            "employee_id": emp.id, "tax_year_id": self.tax_2026.id,
            "previous_income": 600000, "previous_tds": 20000})
        slip = self.slip(emp, OCTOBER)
        self.assertEqual(slip.projected_income, 1350000)
        self.assertEqual(slip.annual_tax, 74100)
        self.assertEqual(slip.tds, 9017)
