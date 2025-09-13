from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class UserCardTrackable(models.Model):
    _name = "user.card.trackable"
    _description = "User Card Trackable"
    _sql_constraints = [
        ('unique_product_category',
         'unique(product_category_id)',
         'Each product category can only be linked to one trackable card.')
    ]

    name = fields.Char(
        string="Name",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New')
    )

    product_category_id = fields.Many2one(
        'product.category',
        string="Product Category",
        required=True,
        help="Select the product category associated with this card."
    )

    trackable = fields.Boolean(
        string="Trackable",
        default=False,
        help="Enable if this item should be trackable."
    )

    @api.model
    def create(self, vals):
        # Assign sequence if name is still 'New'
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('user.card.trackable') or _('New')
        return super().create(vals)
