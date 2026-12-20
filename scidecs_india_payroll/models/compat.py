# -*- coding: utf-8 -*-
"""Small shims so one code base installs on Odoo 18, 19 and 20."""
from odoo import models, release

ODOO_MAJOR = int(str(release.version_info[0]).split("~")[-1].split(".")[0])

# Odoo 19+ ignores ``_sql_constraints``; ``models.Constraint`` does not exist on 18.
HAS_CONSTRAINT = hasattr(models, "Constraint")


def sql_constraints(namespace, *specs):
    """Declare ``(key, definition, message)`` constraints in a model body."""
    if HAS_CONSTRAINT:
        for key, definition, message in specs:
            namespace["_%s" % key] = models.Constraint(definition, message)
    else:
        namespace["_sql_constraints"] = [tuple(spec) for spec in specs]


def employee_gender(employee):
    """``hr.employee.gender`` (18) became ``sex`` (19+, stored on hr.version)."""
    employee = employee.sudo()
    for name in ("sex", "gender"):
        if name in employee._fields:
            return employee[name] or False
    return False


def gender_field_name(env):
    return "sex" if "sex" in env["hr.employee"]._fields else "gender"
