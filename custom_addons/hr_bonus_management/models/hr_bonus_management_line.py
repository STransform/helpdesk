from odoo import models, fields, api
from odoo.exceptions import ValidationError
from dateutil import relativedelta


class HrBonusmanagementLine(models.Model):
    _name = "hr.bonus.management.line"
    _description = "HR Bonus management Line"
    _order = "is_eligible desc"

    bonus_id = fields.Many2one(
        "hr.bonus.management", string="Bonus", ondelete="cascade"
    )
    employee_id = fields.Many2one("hr.employee", string="Employee", required=True, readonly=True)
    employee_department = fields.Many2one(related='employee_id.department_id', string="Department", readonly=True)
    current_wage = fields.Float(string="Current Wage per Month", required=True, readonly=True)
    bonus_amount = fields.Float(string="Bonus Amount")
    is_eligible = fields.Boolean(string="Eligible for Bonus")
    performance = fields.Float(string="Performance Score")