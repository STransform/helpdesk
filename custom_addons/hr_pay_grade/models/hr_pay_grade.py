from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HRPayGradeConfig(models.Model):
    _name = "hr.pay.grade.config"
    _description = "Pay Grade Configuration"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    min_grade = fields.Integer(
        string="Minimum Grade",
        required=True,
        default=1,
        help="The minimum pay grade level allowed.",
        tracking=True,
    )
    max_grade = fields.Integer(
        string="Maximum Grade",
        required=True,
        default=16,
        help="The maximum pay grade level allowed.",
        tracking=True,
    )

    _sql_constraints = [
        (
            "unique_config",
            "CHECK(id = 1)",
            "Only one pay grade configuration record is allowed.",
        ),
    ]

    @api.constrains("min_grade", "max_grade")
    def _check_grade_range(self):
        for record in self:
            if record.min_grade <= 0:
                raise ValidationError("Minimum grade must be a positive number.")
            if record.max_grade <= 0:
                raise ValidationError("Maximum grade must be a positive number.")
            if record.min_grade >= record.max_grade:
                raise ValidationError("Minimum grade must be less than maximum grade.")

    @api.model
    def create(self, vals):
        """Ensure only one configuration record exists."""
        if self.search_count([]) > 0:
            raise ValidationError("Only one pay grade configuration record is allowed.")
        return super(HRPayGradeConfig, self).create(vals)