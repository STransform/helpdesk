# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError

class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    @api.onchange('requisition_id')
    def _onchange_requisition_id(self):
        """Enhanced onchange to populate PO lines from requisition"""
        if not self.requisition_id:
            return

        # Clear any existing order lines
        self.order_line = [(5, 0, 0)]

        # Determine the planned date from the requisition's deadline
        planned_date = self.requisition_id.date_end or fields.Date.today()

        # Prepare values for new lines directly from the requisition
        new_lines_vals = []
        for line in self.requisition_id.line_ids:
            # DEBUG: Check if UOM is available
            print(f"DEBUG - Blanket Order Line: Product: {line.product_id.name}, Qty: {line.product_qty}, UOM: {line.product_uom_id.name if line.product_uom_id else 'None'}")
            
            # Get the product's name and description for the PO line
            product_lang = line.product_id.with_context(
                lang=self.partner_id.lang or self.env.user.lang,
                partner_id=self.partner_id.id,
            )
            name = product_lang.display_name
            if product_lang.description_purchase:
                name += '\n' + product_lang.description_purchase
            
            # Create a dictionary of values for the new order line
            line_vals = {
                'product_id': line.product_id.id,
                'name': name,
                'product_qty': line.product_qty,
                'product_uom': line.product_uom_id.id,
                'price_unit': 0.0,
                'date_planned': planned_date,
            }
            new_lines_vals.append((0, 0, line_vals))

        # Assign the newly prepared lines to the quotation
        self.order_line = new_lines_vals

        # Update other relevant fields from the requisition
        if self.requisition_id.vendor_id:
            self.partner_id = self.requisition_id.vendor_id
