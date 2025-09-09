from odoo import fields, models

class KitType(models.Model):
    """Kit Type model to store kit type details."""
    _name = 'ticket.kit.type'
    _description = 'Kit Type'

    name = fields.Char(string='Kit Type Name', required=True, help='Name of the kit type.')