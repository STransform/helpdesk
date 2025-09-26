from odoo import models, fields

class ContractStage(models.Model):
    _name = 'contract.stage'
    _description = 'Contract Stage'
    _order = 'sequence'

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    is_closed = fields.Boolean(string='Closed Stage')