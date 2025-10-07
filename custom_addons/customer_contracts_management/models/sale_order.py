from odoo import models, fields, api, _

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    contract_id = fields.Many2one('customer.contract', string='Related Contract')
    
    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.partner_id:
            contract = self.env['customer.contract'].search([('partner_id', '=', self.partner_id.id)], limit=1)
            self.contract_id = contract
        else:
            self.contract_id = False