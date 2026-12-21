# -*- coding: utf-8 -*-
{
    "name": "Indian Payroll: PF, ESI",
    "summary": "Free Indian payroll for Odoo Community: salary structures, PF (EPF/EPS/EDLI) "
               "with the EPFO ECR file, ESI, state professional tax, TDS on salary (new and old "
               "regime), loss of pay, payslip PDF and email, salary register",
    "description": """
Indian payroll for Odoo Community: salary structures, PF (EPF/EPS/EDLI) with the EPFO ECR
file, ESI, state professional tax, TDS on salary under the new and old regimes, loss of pay,
payslip PDF and email, and the salary register. Rates live in effective-dated data records.
""",
    "version": "19.0.1.1.0",
    "category": "Human Resources/Payroll",
    "author": "Scidecs",
    "maintainer": "Scidecs",
    "website": "https://www.scidecs.com/contact?source=odoo-store-payroll",
    "support": "hello@scidecs.com",
    "license": "LGPL-3",
    "depends": ["hr", "mail"],
    "data": [
        "security/payroll_security.xml",
        "security/ir.model.access.csv",
        "security/ir_rule_data.xml",
        "data/statutory_rate_data.xml",
        "data/tax_year_data.xml",
        "data/pt_slab_data.xml",
        "report/payslip_report.xml",
        "report/salary_register_report.xml",
        "data/mail_template_data.xml",
        "views/statutory_views.xml",
        "views/salary_views.xml",
        "views/declaration_views.xml",
        "views/payslip_views.xml",
        "views/payroll_run_views.xml",
        "views/hr_employee_views.xml",
        "views/res_config_settings_views.xml",
        "views/menus.xml",
        "data/scidecs_usage_data.xml",
    ],
    "images": ["static/description/cover.png"],
    "application": True,
    "installable": True,
    "auto_install": False,
}
