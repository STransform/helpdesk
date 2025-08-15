from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class PlanTypes(models.Model):
    _name = 'properties.demands'
    _description = 'Demands For Procurement'
    _rec_name = 'demand_name'

    demand_name = fields.Char(string='Demand', required=True) 