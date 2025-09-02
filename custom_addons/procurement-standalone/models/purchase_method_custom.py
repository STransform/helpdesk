from odoo import models, fields, api

class PurchaseMethodCustom(models.Model):
    _name = 'purchase.method.custom'
    _description = 'Purchase Method Custom'

    name = fields.Char(string='procurement Method', required=True)
    prodtype_ids = fields.One2many('purchase.methods.prodtypes', 'method_id', string='Product Types')
    notes = fields.Text(string='Terms And Conditions')



class PurchaseMethodsProdtypes(models.Model):
    _name = 'purchase.methods.prodtypes'
    _description = 'Purchase Methods Product Types'

    name = fields.Selection([
        ('goods', 'Goods'),
        ('works', 'Works'),
        ('consultancy', 'Consultancy')
    ], string='Product Type', required=True)
    max_price_limit = fields.Float(string='Maximum Price Limit', required=True)
    method_id = fields.Many2one('purchase.method.custom', string='Purchase Method', ondelete='cascade')

    _sql_constraints = [
        ('unique_product_type_per_method', 'unique(method_id, name)', 'Each product type can be selected only once per purchase method.')
    ]