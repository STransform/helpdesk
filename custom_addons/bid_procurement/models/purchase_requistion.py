# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

class PurchaseRequisition(models.Model):
    _inherit = "purchase.requisition"

    # ADD THIS METHOD: Auto-populate from requisition lines
    @api.model
    def create(self, vals):
        """Override create to auto-populate quantities from requisition lines"""
        requisition = super(PurchaseRequisition, self).create(vals)
        
        # Auto-populate lines if procurement reference is set
        if requisition.procurement_reference_id:
            requisition._populate_lines_from_requisitions()
            
        return requisition

    def _populate_lines_from_requisitions(self):
        """Populate Blanket Order lines from linked requisition demands"""
        self.ensure_one()
        
        procurement_stage = self.procurement_reference_id
        
        if not procurement_stage:
            return
        
        # CLEAR EXISTING LINES FIRST to prevent duplicates
        self.line_ids.unlink()
            
        # Collect all products from requisition demands
        all_products = {}
        
        # Process purchase.requisition.custom requests
        for req in procurement_stage.request_ids:
            for demand in req.procurement_demand_id:
                if demand.product_id:
                    product_id = demand.product_id.id
                    quantity = demand.quantity
                    # Get UOM from custom requisition - use product's default UOM
                    uom_id = demand.product_id.uom_id.id
                    print(f"DEBUG - Custom: Product {demand.product_id.name}, Qty: {quantity}, UOM: {demand.product_id.uom_id.name}")
                    
                    if product_id not in all_products:
                        all_products[product_id] = {
                            'product_id': demand.product_id.id,
                            'product_qty': 0.0,
                            'product_uom_id': uom_id,
                            'source_type': 'custom',  # ✅ MARK SOURCE TYPE
                        }
                    all_products[product_id]['product_qty'] += quantity
        
        # Process purchase.requisition.ceo requests  
        for req in procurement_stage.request_ceo_ids:
            for demand in req.procurement_demand_id:
                if demand.demand_id and demand.demand_id.product_id:
                    product_id = demand.demand_id.product_id.id
                    quantity = demand.quantity
                    # Get UOM from CEO requisition - use unit_of_measurements field
                    uom_id = demand.unit_of_measurements.id if demand.unit_of_measurements else demand.demand_id.product_id.uom_id.id
                    uom_name = demand.unit_of_measurements.name if demand.unit_of_measurements else demand.demand_id.product_id.uom_id.name
                    print(f"DEBUG - CEO: Product {demand.demand_id.product_id.name}, Qty: {quantity}, UOM: {uom_name}")
                    
                    if product_id not in all_products:
                        all_products[product_id] = {
                            'product_id': demand.demand_id.product_id.id,
                            'product_qty': 0.0,
                            'product_uom_id': uom_id,
                            'source_type': 'ceo',  # ✅ MARK SOURCE TYPE
                        }
                    all_products[product_id]['product_qty'] += quantity
        
        # Create requisition lines for the blanket order
        new_lines = []
        for product_data in all_products.values():
            line_vals = {
                'requisition_id': self.id,
                'product_id': product_data['product_id'],
                'product_qty': product_data['product_qty'],
                'product_uom_id': product_data['product_uom_id'],
                'original_requisition_qty': product_data['product_qty'],
                'source_type': product_data['source_type'],  # ✅ STORE SOURCE TYPE
                'price_unit': 0.0,
            }
            print(f"DEBUG - Creating line: Product ID {product_data['product_id']}, Qty: {product_data['product_qty']}, UOM ID: {product_data['product_uom_id']}, Source: {product_data['source_type']}")
            new_lines.append((0, 0, line_vals))
        
        if new_lines:
            self.write({'line_ids': new_lines})
            print(f"DEBUG - Successfully created {len(new_lines)} lines with UOM")

    # ADD THIS: Onchange for procurement_reference_id field
    @api.onchange('procurement_reference_id')
    def _onchange_procurement_reference_id(self):
        """Auto-populate lines when Procurement Reference is set"""
        if self.procurement_reference_id and not self.line_ids:
            self._populate_lines_from_requisitions()


class PurchaseRequisitionLine(models.Model):
    _inherit = "purchase.requisition.line"

    # Store the original quantity from requisition for validation
    original_requisition_qty = fields.Float(
        string="Original Requisition Quantity",
        help="Quantity from the original procurement requisition",
        store=True
    )
    
    # Store the source type (custom or ceo)
    source_type = fields.Selection(
        [
            ('custom', 'Custom Requisition'),
            ('ceo', 'CEO Requisition'),
        ],
        string="Source Type",
        help="Indicates whether this line came from custom or CEO requisition",
        store=True
    )

    @api.onchange('product_qty')
    def _onchange_product_qty_validation(self):
        """Real-time validation when user changes quantity in UI"""
        for line in self:
            # STRICTER VALIDATION FOR CEO REQUISITIONS
            if line.source_type == 'ceo' and line.original_requisition_qty:
                # For CEO requisitions, prevent ANY changes
                if line.product_qty != line.original_requisition_qty:
                    line.product_qty = line.original_requisition_qty
                    return {
                        'warning': {
                            'title': _("Modification Not Allowed"),
                            'message': _(
                                "❌ CEO Requisition quantities cannot be modified!\n"
                                "Product: %s\n"
                                "Original Quantity: %s\n"
                                "CEO requisition quantities are locked and cannot be changed."
                            ) % (line.product_id.name, line.original_requisition_qty)
                        }
                    }
            
            # EXISTING VALIDATION FOR CUSTOM REQUISITIONS
            elif line.original_requisition_qty and line.product_qty > line.original_requisition_qty:
                line.product_qty = line.original_requisition_qty
                return {
                    'warning': {
                        'title': _("Quantity Limit Exceeded"),
                        'message': _(
                            "❌ Quantity automatically reset to original limit!\n"
                            "Product: %s\n"
                            "Maximum Allowed: %s\n"
                            "You cannot increase quantity beyond the original requisition."
                        ) % (line.product_id.name, line.original_requisition_qty)
                    }
                }

    @api.constrains('product_qty')
    def _check_quantity_not_exceed_requisition(self):
        """Server-side validation to prevent saving exceeded quantities"""
        for line in self:
            # STRICTER VALIDATION FOR CEO REQUISITIONS
            if line.source_type == 'ceo' and line.original_requisition_qty:
                if line.product_qty != line.original_requisition_qty:
                    raise ValidationError(_(
                        "❌ CEO Requisition Modification Blocked!\n\n"
                        "Product: %s\n"
                        "Original CEO Requisition Quantity: %s\n"
                        "You tried to set: %s\n\n"
                        "CEO requisition quantities are locked and cannot be modified. "
                        "Please revert to the original quantity: %s"
                    ) % (line.product_id.name, line.original_requisition_qty, line.product_qty, line.original_requisition_qty))
            
            # EXISTING VALIDATION FOR CUSTOM REQUISITIONS
            elif line.original_requisition_qty and line.product_qty > line.original_requisition_qty:
                raise ValidationError(_(
                    "❌ Quantity Validation Failed!\n\n"
                    "Product: %s\n"
                    "Original Requisition Quantity: %s\n"
                    "You tried to set: %s\n\n"
                    "You cannot increase quantities beyond the original procurement requisition."
                ) % (line.product_id.name, line.original_requisition_qty, line.product_qty))

    def write(self, vals):
        """Override write to strictly validate quantity changes"""
        if 'product_qty' in vals:
            for line in self:
                new_qty = vals['product_qty']
                
                # STRICTER VALIDATION FOR CEO REQUISITIONS
                if line.source_type == 'ceo' and line.original_requisition_qty:
                    if new_qty != line.original_requisition_qty:
                        raise ValidationError(_(
                            "❌ Save Blocked: CEO requisition quantity cannot be modified!\n\n"
                            "Product: %s\n"
                            "Original CEO Quantity: %s\n"
                            "You tried to save: %s\n\n"
                            "CEO requisition quantities are locked and cannot be changed."
                        ) % (line.product_id.name, line.original_requisition_qty, new_qty))
                
                # EXISTING VALIDATION FOR CUSTOM REQUISITIONS
                elif line.original_requisition_qty and new_qty > line.original_requisition_qty:
                    raise ValidationError(_(
                        "❌ Save Blocked: Quantity exceeds original requisition!\n\n"
                        "Product: %s\n"
                        "Maximum Allowed: %s\n"
                        "You tried to save: %s"
                    ) % (line.product_id.name, line.original_requisition_qty, new_qty))
        
        return super(PurchaseRequisitionLine, self).write(vals)