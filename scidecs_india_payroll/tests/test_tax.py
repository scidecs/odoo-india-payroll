# -*- coding: utf-8 -*-
from odoo.tests import tagged

from .common import PayrollCase


@tagged("post_install", "-at_install")
class TestIncomeTax(PayrollCase):
    """Yearly tax for tax year 2026-27, worked by hand."""

    def tax(self, income, regime):
        return self.tax_2026.annual_tax(income, regime)["total"]

    def test_new_regime_rebate_up_to_12_lakh(self):
        # Slab tax 20,000 + 40,000 = 60,000, fully rebated under 87A.
        self.assertEqual(self.tax(1200000, "new"), 0)

    def test_new_regime_marginal_relief(self):
        # Slab tax 61,500 but tax may not exceed income above 12 lakh: 10,000 + 4% cess.
        self.assertEqual(self.tax(1210000, "new"), 10400)

    def test_new_regime_15_lakh(self):
        # 20,000 + 40,000 + 45,000 = 1,05,000 + 4,200 cess.
        self.assertEqual(self.tax(1500000, "new"), 109200)

    def test_old_regime_10_lakh(self):
        # 12,500 + 1,00,000 = 1,12,500 + 4,500 cess.
        self.assertEqual(self.tax(1000000, "old"), 117000)

    def test_old_regime_rebate(self):
        # 5 lakh: slab tax 12,500, rebate 12,500.
        self.assertEqual(self.tax(500000, "old"), 0)

    def test_taxable_income_rounded_to_ten(self):
        self.assertEqual(self.tax_2026.annual_tax(1425004, "new")["taxable"], 1425000)

    def test_surcharge_marginal_relief(self):
        # New regime, 50,10,000: slab tax 10,83,000; 10% surcharge would be 1,08,300.
        # Tax at 50 lakh is 10,80,000, so tax + surcharge may not exceed 10,90,000:
        # surcharge is cut to 7,000. Total (10,83,000 + 7,000) x 1.04 = 11,33,600.
        result = self.tax_2026.annual_tax(5010000, "new")
        self.assertEqual(result["tax"], 1083000)
        self.assertAlmostEqual(result["surcharge"], 7000, places=2)
        self.assertEqual(result["total"], 1133600)

    def test_surcharge_full(self):
        # 60 lakh, new regime: 3,00,000 up to 24 lakh + 30% of 36 lakh = 13,80,000.
        # Surcharge 10% = 1,38,000 (no marginal relief). With cess: 15,78,720.
        result = self.tax_2026.annual_tax(6000000, "new")
        self.assertEqual(result["tax"], 1380000)
        self.assertAlmostEqual(result["surcharge"], 138000, places=2)
        self.assertEqual(result["total"], 1578720)
