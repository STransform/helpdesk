from odoo import api, fields, models
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class HrPayGradeIncrement(models.Model):
    _name = "hr.pay.grade.increment"
    _description = "Pay Grade Increment"
    _inherit = ['mail.thread']
    _rec_name = "increment"

    @api.model
    def _get_next_increment(self, pay_grade_id):
        if not pay_grade_id:
            return False
        all_increments = set(range(1, 10))
        used_increments = set(
            int(inc.increment)
            for inc in self.env['hr.pay.grade.increment'].search([
                ('pay_grade_id', '=', pay_grade_id)
            ])
        )
        available_increments = sorted(all_increments - used_increments)
        return str(available_increments[0]) if available_increments else False

    pay_grade_id = fields.Many2one(
        "hr.pay.grade",
        string="Pay Grade",
        required=True,
        ondelete="cascade",
        tracking=True,
    )
    increment = fields.Selection(
        selection=[(str(i), f"Step {i}") for i in range(1, 10)],
        string="Step",
        required=True,
        help="The increment step (1-9). Automatically assigned.",
        tracking=True,
        compute='_compute_increment',
        store=True,
        readonly=True,
    )
    salary = fields.Float(
        string="Incremented Salary",
        required=True,
        tracking=True,
    )

    _sql_constraints = [
        (
            "increment_unique",
            "unique(pay_grade_id, increment)",
            "Each step within a pay grade must be unique.",
        ),
    ]

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        _logger.info("Fields in hr.pay.grade.increment: %s", self._fields.keys())
        return super().fields_get(allfields, attributes)

    @api.depends('pay_grade_id')
    def _compute_increment(self):
        for record in self:
            if not record.increment and record.pay_grade_id:
                record.increment = self._get_next_increment(record.pay_grade_id.id)

    def name_get(self):
        return [(record.id, f"Step {record.increment} - Grade {record.pay_grade_id.name}") for record in self]

    @api.constrains("salary")
    def _check_salary_within_bounds(self):
        for record in self:
            if not (
                record.pay_grade_id.base_salary
                <= record.salary
                <= record.pay_grade_id.ceiling_salary
            ):
                raise ValidationError(
                    f"Salary ({record.salary}) must be between the base salary "
                    f"({record.pay_grade_id.base_salary}) and ceiling salary "
                    f"({record.pay_grade_id.ceiling_salary}) of Grade {record.pay_grade_id.name}."
                )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("increment") and vals.get("pay_grade_id"):
                next_increment = self._get_next_increment(vals["pay_grade_id"])
                if not next_increment:
                    raise ValidationError(
                        "No available steps left (1-9) for this pay grade."
                )
                vals["increment"] = next_increment
        return super(HrPayGradeIncrement, self).create(vals_list)

    @api.onchange('salary')
    def _onchange_salary(self):
        for record in self:
            if not record.pay_grade_id or not record.increment:
                continue
            current_salary = record.salary
            pay_grade = record.pay_grade_id
            increment = record.increment
            next_step = str(int(increment) + 1)

            if current_salary <= pay_grade.base_salary:
                raise ValidationError("Salary must be greater than the base salary.")
            if current_salary >= pay_grade.ceiling_salary:
                raise ValidationError("Salary must be less than the ceiling salary.")
            
            next_increment = pay_grade.increment_steps._origin.filtered(lambda x: x.increment == next_step)
            print("next_increment:+=====================>>>>>>>", next_increment,next_increment.salary,next_increment.increment)
            print("current_salary:+=====================>>>>>>>", current_salary)
            if next_increment and current_salary >= next_increment.salary:
                raise ValidationError(f"Salary for Step {increment} must be less than Step {next_step}.")