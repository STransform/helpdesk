from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class PlanTypes(models.Model):
    _name = 'procurement.demands'
    _description = 'Demands For Procurement'

    requsition_id = fields.Many2one('purchase.requisition.custom', string='plan reference', ondelete='cascade', readonly=True)
    # demand_name = fields.Char(string='Demand', required=True) 
    product_id = fields.Many2one('product.product', string='Product', required=True) 
    demand_type = fields.Selection([
        ('goods', 'Goods'),
        ('services', 'Services'),
        ('works', 'Works')
    ], string='Demand Type', required=True)
    quantity = fields.Float(string="Quantity", required=True, default=1.0)
    unit_price = fields.Float(string="Estimated Unit Price", required=True)
    estimated_cost = fields.Float(string='Subtotal', compute='_compute_estimated_cost', store=True)
    unit_of_measurements = fields.Many2one('uom.uom', string='Unit of Measure', required=True)
    is_exceeding_plan = fields.Boolean(string="Exceeds Plan", compute="_compute_is_exceeding_plan", store=True)
    description = fields.Text(string="Description")

    # Compute the estimated cost
    @api.depends('quantity', 'unit_price')
    def _compute_estimated_cost(self):
        for record in self:
            record.estimated_cost = record.quantity * record.unit_price


    # Check if the demand quantity exceeds the planned quantity
    @api.depends('quantity', 'product_id', 'requsition_id.procurement_plan_id')
    def _compute_is_exceeding_plan(self):
        for demand in self:
            if not demand.product_id or not demand.requsition_id.procurement_plan_id:
                demand.is_exceeding_plan = False
                continue

            # Fetch the procurement plan and its quarters
            plan = demand.requsition_id.procurement_plan_id
            planned_quantity = 0

            # Sum up the planned quantities from all quarters
            for quarter in ['procurement_plans', 'procurement_plans_round2', 
                            'procurement_plans_round3', 'procurement_plans_round_four']:
                planned_lines = plan[quarter].filtered(lambda l: l.product_id == demand.product_id)
                planned_quantity += sum(line.quantity for line in planned_lines)

            # Compare demand quantity with planned quantity
            demand.is_exceeding_plan = demand.quantity > planned_quantity

    # Validate the demand quantity against the plan
    @api.constrains('quantity')
    def _check_quantity_against_plan(self):
        for demand in self:
            if demand.is_exceeding_plan:
                raise ValidationError(_(
                    "The demand quantity for the product '%s' exceeds the planned quantity in the procurement plan." 
                    % demand.product_id.display_name
                ))

    

    @api.constrains('quantity')
    def _check_positive_values(self):
        for record in self:
            if record.quantity <= 0:
                raise ValidationError("Quantity must be greater than zero.")

   