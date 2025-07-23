from odoo import fields, models


class PromotionType(models.Model):
    """This model is used for the Promotion Type of Employee"""
    _name = 'promotion.type'
    _description = 'Promotion Type'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'promotion_type'

    promotion_type = fields.Text(string='Promotion Type', help='Promotion type')
