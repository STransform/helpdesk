from odoo import models, fields

class ContractTag(models.Model):
    _name = 'contract.tag'
    _description = 'Contract Tag'

    name = fields.Char(required=True)
    color = fields.Integer(default=0)