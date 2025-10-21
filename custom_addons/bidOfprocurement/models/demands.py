from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
class PlanTypes(models.Model):
    _inherit = "properties.demands"

    product_id = fields.Many2one(
        'product.product', string='Product', required=True,
        help='Product associated with this demand.'
    )