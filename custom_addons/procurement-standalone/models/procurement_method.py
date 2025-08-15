from odoo import fields, models


class ProcurementMethod(models.Model):
    _name = 'procurement.method'
    _description = 'Promotion Type'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'procurement_method'

    procurement_method = fields.Char(string='Procurement Method', help='Procurement Method')
