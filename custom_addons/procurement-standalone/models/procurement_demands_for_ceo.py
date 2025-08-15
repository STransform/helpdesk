from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class ProcurementDemandsForCeo(models.Model):
    _name = 'procurement.demands.ceo'
    _description = 'Demands For Procurement'

    requsition_id = fields.Many2one('purchase.requisition.ceo', string='plan reference', ondelete='cascade', readonly=True)
    demand_id = fields.Many2one('properties.demands', string='Demand', required=True)
    demand_type = fields.Selection([
        ('goods', 'Goods'),
        ('services', 'Services'),
        ('works', 'Works')
    ], string='Demand Type', required=True)
    quantity = fields.Float(string="Quantity", required=True, default=1.0)
    unit_price = fields.Float(string="Estimated Unit Price")
    estimated_cost = fields.Float(string='Subtotal', compute='_compute_estimated_cost', store=True)
    unit_of_measurements = fields.Many2one('uom.uom', string='Unit of Measure', required=True)
    description = fields.Text(string="Description")
    # Compute the estimated cost
    @api.depends('quantity', 'unit_price')
    def _compute_estimated_cost(self):
        for record in self:
            record.estimated_cost = record.quantity * record.unit_price



    @api.constrains('quantity')
    def _check_positive_values(self):
        for record in self:
            if record.quantity <= 0:
                raise ValidationError("Quantity must be greater than zero.")


   

   