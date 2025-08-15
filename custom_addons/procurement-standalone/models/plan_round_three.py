from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class PlanTypes(models.Model):
    _name = 'procurement.plan.round3'
    _description = 'plans for procurement'


    # departement_plan_id = fields.Many2one('department.plan', string='plan reference',  ondelete='cascade', readonly=True)
    procurement_id = fields.Many2one('procurement.plan.yearly', string='plan reference', ondelete='cascade', readonly=True)
    product_id = fields.Many2one('product.product', string='Product', required=True)
    quantity = fields.Float(string='Quantity', required=True)
    estimated_unit_price = fields.Float(string='Estimated Unit Price', required=True)
    estimated_total_price = fields.Float(string='Estimated Total Price', compute='_compute_estimated_total_price', store=True)
    procument_method = fields.Many2one('procurement.method', string='Procurement Method', required=True)
    is_executed_qtr1= fields.Boolean(string='Execution of QTR 3', default=False)
    unit_of_measure = fields.Many2one('uom.uom', string='Unit of Measure')




    @api.depends('quantity', 'estimated_unit_price')
    def _compute_estimated_total_price(self):
        for record in self:
            record.estimated_total_price = record.quantity * record.estimated_unit_price

    @api.depends('quantity_round2', 'estimated_unit_price_round2')
    def _compute_estimated_total_price_round2(self):
        for record in self:
            record.estimated_total_price_round2 = record.quantity_round2 * record.estimated_unit_price_round2


    @api.constrains('quantity', 'estimated_unit_price')
    def _check_positive_values(self):
        for record in self:
            if record.quantity < 0:
                raise ValidationError("Quantity must be greater than zero. Check your quarter 1 entries")
            if record.estimated_unit_price <= 0:
                raise ValidationError("Estimated Unit Price must be greater than zero. Check your quarter 1 entries")


   
    @api.constrains('quantity', 'estimated_unit_price')
    def _check_positive_values(self):
        for record in self:
            if record.quantity <= 0:
                raise ValidationError("Quantity must be greater than zero. Check your quarter 1 entries")
            if record.estimated_unit_price <= 0:
                raise ValidationError("Estimated Unit Price must be greater than zero. Check your quarter 1 entries")


   
