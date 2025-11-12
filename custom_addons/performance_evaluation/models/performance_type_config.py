from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class PerformanceTypeConfiguration(models.Model):
    _name = 'performance.type.config'
    _description = 'Performance Type Configuration'
    name = fields.Char(string='Configuration Name', compute='_compute_name', required=True, index=True)

    performance_type_id = fields.Many2one(
        'performance.type',
        string='Performance Type',
        required=True,
        tracking=True,
    )

    employee_ids = fields.Many2many(
        'hr.employee',
        string='Employees',
        required=True,
        help='Employees who belong to this performance type configuration'
    )
    
    @api.depends('performance_type_id')
    def _compute_name(self):
        for record in self:
            record.name = _("Config: %s") % (
                record.performance_type_id.name if record.performance_type_id else "Undefined"
            )

    @api.constrains('employee_ids')
    def _check_unique_employee(self):
        """Ensure that the same employee cannot belong to multiple performance configs."""
        for record in self:
            if record.employee_ids:
                # Find if any of these employees appear in other configs
                overlapping = self.search([
                    ('id', '!=', record.id),
                    ('employee_ids', 'in', record.employee_ids.ids),
                    ('active', '=', True)
                ])
                if overlapping:
                    overlapping_emps = overlapping.mapped('employee_ids').filtered(
                        lambda emp: emp.id in record.employee_ids.ids
                    )
                    employee_names = ', '.join(overlapping_emps.mapped('name'))
                    raise ValidationError(_(
                        "The following employees are already assigned to another Performance Type Configuration:\n%s"
                    ) % employee_names)

    _sql_constraints = [
        (
            'unique_performance_type',
            'unique(performance_type_id)',
            'You cannot configure the same performance type more than once.'
        ),
    ]

    active = fields.Boolean(default=True)
