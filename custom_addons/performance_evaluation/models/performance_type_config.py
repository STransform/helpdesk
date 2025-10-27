from odoo import models, fields, api, _

class PerformanceTypeConfiguration(models.Model):
    _name = 'performance.type.config'
    _description = 'Performance Type Configuration'

    performance_type = fields.Selection(
        [
            ('expert', 'Expert'),
            ('management', 'Management'),
        ],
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
    
    _sql_constraints = [
        (
            'unique_performance_type',
            'unique(performance_type)',
            'You cannot configure the same performance type more than once.'
        ),
    ]

    active = fields.Boolean(default=True)
