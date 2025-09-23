from odoo import models, fields

class ContractPlan(models.Model):
    _name = 'contract.plan'
    _description = 'Contract Plan'

    name = fields.Char(required=True)
    description = fields.Text()