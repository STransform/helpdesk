from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
import logging
_logger = logging.getLogger(__name__)

class StoreReturnReceiveWizard(models.TransientModel):
    _name = 'store.return.receive.wizard'
    _description = 'Store Return Receive Wizard'

    return_id = fields.Many2one('store.return.note', string='Store Return Note')
    to_location_id = fields.Many2one(
        'stock.location',
        string='Destination Location',
        required=True,
        domain=[('usage', '=', 'internal')]
    )

    def action_confirm_receive(self):
        """Confirm the receive action and update stock quantities with returned products."""
        self.ensure_one()
        return_note = self.return_id

        # Process each line in the return note
        for line in return_note.line_ids:
            if line.quantity_returned > 0:
                product = line.product_id

                try:
                    # Update the user card for the returned product
                    self._update_user_card(line)

                    product_uom = product.uom_id
                    # Define stock move values
                    move_vals = {
                        'name': f'Return: {return_note.name or ""}',
                        'product_id': product.id,
                        'product_uom_qty': line.quantity_returned,
                        'product_uom': product_uom.id,
                        'location_id': self.env.ref('stock.stock_location_customers').id,
                        'location_dest_id': self.to_location_id.id,
                        'origin': return_note.name,
                        'state': 'draft',
                    }
                    # Create the stock move
                    move = self.env['stock.move'].create(move_vals)

                    # Define stock move line values
                    move_line_vals = {
                        'product_id': product.id,
                        'product_uom_id': product_uom.id,
                        'qty_done': line.quantity_returned,
                        'location_id': move.location_id.id,
                        'location_dest_id': move.location_dest_id.id,
                        'move_id': move.id,
                    }
                    # Create the stock move line
                    self.env['stock.move.line'].create(move_line_vals)

                    # Process the stock move using public methods
                    move._action_confirm()
                    move._action_done()

                    # Verify stock update for storable products (optional)
                    if product.type == 'product':
                        quant = self.env['stock.quant'].search([
                            ('product_id', '=', product.id),
                            ('location_id', '=', self.to_location_id.id),
                        ], limit=1)                     

                except Exception as e:
                    _logger.error(f"Error processing return line: {e}")
                    raise
        # Update the return note status
        return_note.write({
            'receive_status': 'received',
            'received_by': self.env.user.id
        })
        # Send success notification
        title = "Return Product Received"
        message = f"Return product request has been received and moved to {self.to_location_id.name}."
        self.env.user.notify_success(title=title, message=message)
        # Close the wizard
        return {'type': 'ir.actions.act_window_close'}

    def _update_user_card(self, return_line):
        """Update the user card for the returned product."""
        # Find the employee linked to the return note
        employee = self.env['hr.employee'].search([('user_id', '=', return_line.srn_id.return_by.id)], limit=1)
        if not employee:
            raise UserError(_("No employee found for the returning user."))

        # Find the user card linked to the employee
        user_card = self.env['user.card'].search([('employee_id', '=', employee.id)], limit=1)
        if not user_card:
            raise UserError(_("No user card found for the employee."))

        # Find the product line in the user card
        product_line = user_card.property_ids.filtered(lambda p: p.product_id == return_line.product_id)
        if not product_line:
            raise UserError(_("Product %s is not available in the user's card.") % return_line.product_id.name)

        # Deduct the returned quantity from the user card
        if return_line.quantity_returned > product_line.quantity:
            raise UserError(_("Returned quantity cannot exceed the available quantity in the user's card."))

        product_line.quantity -= return_line.quantity_returned

        # If the quantity becomes zero, remove  the product line
        if product_line.quantity <= 0:
            product_line.unlink()  # to removeproduct from productline
            # or product_line.write({'active': False})