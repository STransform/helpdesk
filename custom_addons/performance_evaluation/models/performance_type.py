from odoo import models, fields


class PerformanceType(models.Model):
    _name = 'performance.type'
    _description = 'Performance Type'

    name = fields.Char(string='Name', required=True, index=True)
    code = fields.Char(string='Code', required=True, index=True,
                       help='Short code used for migrations/legacy mapping')
    active = fields.Boolean(default=True)
