from odoo import models, fields

class ContractType(models.Model):
    _name = 'contract.type'
    _description = 'Contract Type'

    name = fields.Char(required=True)
    billing_interval = fields.Selection([('monthly', 'Monthly'), ('yearly', 'Yearly')], default='monthly')