from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare

class UserCard(models.Model):
    _name = 'user.card'
    _description = 'User Card'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'

    # name = fields.Char(
    #     string="Card NO.",
    #     readonly=True,
    #     copy=False,
    #     tracking=True,
    #     default=lambda self: _('New')
    # )
    name = fields.Char(
        string="Card NO.", 
        default=lambda self: _('New'), 
        readonly=True, 
        copy=False, 
        help="Card Number of the user card", 
        tracking = True
    )

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, tracking=True)
    property_ids = fields.One2many('user.card.product.line', 'card_id', string='Properties')
    department_id = fields.Many2one('hr.department', string='Department', related='employee_id.department_id', store=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', related='employee_id.parent_id', store=True)
    # Related field to fetch profile picture
    employee_image = fields.Binary(string='Employee Image', related='employee_id.image_1920')
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('issued', 'Issued')
    ], string='Status', default='draft', readonly=True, tracking=True)
    
    has_unissued_lines = fields.Boolean(compute='_compute_has_unissued_lines', store=False)

    @api.depends('property_ids.issued')
    def _compute_has_unissued_lines(self):
        for rec in self:
            rec.has_unissued_lines = any(not l.issued for l in rec.property_ids)
    
    # @api.model_create_multi
    # def create(self, vals_list):
    #     for vals in vals_list:
    #         name = vals.get('name')
    #         if not name or name == _('New'):
    #             vals['name'] = self.env['ir.sequence'].next_by_code('user.card') or _('New')
    #     return super(UserCard, self).create(vals_list)

    @api.model_create_multi
    def create(self, vals_list):
        """Automatically generate a Card number for new user card."""
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('user.card') or _('New')
        return super(UserCard, self).create(vals_list)

    @api.constrains('employee_id')
    def _check_employee_id(self):
        for rec in self:
            if self.search([('employee_id', '=', rec.employee_id.id), ('id', '!=', rec.id)]):
                raise UserError("Employee already has a card")

    # atleast there must be on line
    @api.constrains('property_ids')
    def _check_property_ids(self):
        if self.env.context.get('allow_empty_properties'):
            return
        for rec in self:
            if not rec.property_ids:
                raise UserError("There must be atleast one property")

            # check if the line is unique 
            # product_ids = rec.property_ids.mapped('product_id')
            # if len(product_ids) != len(rec.property_ids):
            #     raise UserError("Duplicate products are not allowed")

    # def action_issue_products(self):
    #     for record in self:
    #         unissued_lines = record.property_ids.filtered(lambda l: not l.issued)
    #         if not unissued_lines:
    #             raise UserError("All products are already issued.")

    #         # Create and validate stock moves to decrease product quantity
    #         picking_type = self.env.ref('stock.picking_type_out')
    #         source_location = picking_type.default_location_src_id
    #         dest_location = self.env.ref('stock.stock_location_customers')

    #         picking = self.env['stock.picking'].create({
    #             'picking_type_id': picking_type.id,
    #             'location_id': source_location.id,
    #             'location_dest_id': dest_location.id,
    #             'origin': record.name,
    #         })

    #         for line in unissued_lines:
    #             move = self.env['stock.move'].create({
    #                 'name': f'User Card: {record.name}',
    #                 'product_id': line.product_id.id,
    #                 'product_uom_qty': line.quantity,
    #                 'product_uom': line.uom_id.id,
    #                 'picking_id': picking.id,
    #                 'location_id': source_location.id,
    #                 'location_dest_id': dest_location.id,
    #             })
                
    #             # For non-serialized products, create a single move line
    #             self.env['stock.move.line'].create({
    #                 'move_id': move.id,
    #                 'product_id': line.product_id.id,
    #                 'product_uom_id': line.uom_id.id,
    #                 'location_id': source_location.id,
    #                 'location_dest_id': dest_location.id,
    #                 'quantity': line.quantity,
    #             })
            
    #         picking.action_confirm()
    #         picking.action_assign()
            
    #         # Set the quantity on the move
    #         for move in picking.move_ids_without_package:
    #             move.quantity = move.product_uom_qty
            
    #         picking.button_validate()

    #         unissued_lines.write({'issued': True})

    #         # Set state to issued if all lines are issued
    #         if all(l.issued for l in record.property_ids):
    #             record.state = 'issued'

    #     self.env.user.notify_success(
    #         title=_("Products Issued"),
    #         message=_("The products have been issued to the employee."),
    #     )


class UserCardProductLine(models.Model):
    _name = 'user.card.product.line'
    _description = 'User Card Product Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'serial_no'

    card_id = fields.Many2one('user.card', string='User Card', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Product', required=True, tracking=True)
    quantity = fields.Float(string='Quantity', required=True, default=1.0, tracking=True)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', required=True, default = lambda self: self.env.ref('uom.product_uom_unit').id)
    lot_id = fields.Many2one(
        'stock.lot',
        string='Serial No',
        domain="[('product_id', '=', product_id), ('id', 'in', available_lot_ids)]",
        help="Select an available serial number for serialized products.",
        tracking=True
    )
    available_lot_ids = fields.Many2many(
        'stock.lot',
        string='Available Serials',
        compute='_compute_available_lot_ids',
        store=False
    )
    serial_no = fields.Char(
        string='Serial No',
        compute='_compute_serial_info',
        store=True
    )
    specification = fields.Char(
        string='Specification',
        compute='_compute_serial_info',
        store=True
    )
    product_code = fields.Char(string='Product Code')
    unit_price = fields.Float(related='product_id.lst_price', string="Unit Price", readonly=True)
    

    total_price = fields.Float(
        string='Total Price',
        compute='_compute_total_price',
        store=True
    )
    issued = fields.Boolean(string='Issued', default=False, readonly=True)
    status = fields.Selection([
        ('returned', 'Returned'),
        ('Partially', 'Partially Returned'),
        ('good', 'Good'),
        ('damaged', 'Damaged'),
        ('lost', 'Lost'), 
        ('onhand', 'On Hand')
    ], string='Status', default='onhand', tracking=True)
    is_serialized = fields.Boolean(string='Is Serialized', compute='_compute_is_serialized', store=False)
    serial_line_ids = fields.One2many('user.card.product.line.serial', 'line_id', string='Serial Lines')

    @api.depends('unit_price', 'quantity')
    def _compute_total_price(self):
        for rec in self:
            rec.total_price = rec.unit_price * rec.quantity

    @api.depends('product_id')
    def _compute_is_serialized(self):
        for rec in self:
            rec.is_serialized = rec.product_id.tracking == 'serial' if rec.product_id else False

    @api.depends('lot_id', 'serial_line_ids')
    def _compute_serial_info(self):
        for rec in self:
            serials = []
            specs = []

            if rec.lot_id:
                lot_name = rec.lot_id.name or ''
                if lot_name:
                    serials.append(lot_name)
                if rec.lot_id.product_id and rec.lot_id.product_id.description:
                    specs.append(rec.lot_id.product_id.description)

            if rec.serial_line_ids:
                for lot_name in rec.serial_line_ids.mapped('lot_id.name'):
                    if lot_name and lot_name not in serials:
                        serials.append(lot_name)
                for spec in rec.serial_line_ids.mapped('specification'):
                    if spec and spec not in specs:
                        specs.append(spec)

            rec.serial_no = ', '.join(serials) if serials else ''
            rec.specification = ', '.join(specs) if specs else ''

    @api.depends('product_id')
    def _compute_available_lot_ids(self):
        for rec in self:
            if not rec.product_id or rec.product_id.tracking != 'serial':
                rec.available_lot_ids = False
                continue

            available_lots = rec._get_available_lots(rec.product_id)
            rec.available_lot_ids = available_lots

    # qunaity must be greater than zero
    @api.constrains('quantity')
    def _check_quantity(self):
        for rec in self:
            if rec.quantity <= 0:
                raise UserError("Quantity must be greater than zero")
            if rec.is_serialized:
                if rec.quantity != 1:
                    raise UserError("Quantity must be 1 for serialized product %s" % rec.product_id.name)
                if not rec.lot_id:
                    raise UserError("Serial number is required for serialized product %s" % rec.product_id.name)

    @api.constrains('product_id')
    def _check_product_id(self):
        for rec in self:
            if not rec.product_id.product_tmpl_id.is_user_card_product:
                raise UserError("Product %s is not a user card product" % rec.product_id.name)

    # @api.constrains('product_id', 'quantity')
    # def _check_stock(self):
    #     for rec in self:
    #         if rec.product_id.qty_available < rec.quantity:
    #             raise UserError("Not enough stock for product %s. Available: %s, Requested: %s" % (rec.product_id.name, rec.product_id.qty_available, rec.quantity))

    @api.model_create_multi
    def create(self, vals_list):
        lines = self.env['user.card.product.line']
        for vals in vals_list:
            product_id = vals.get('product_id')
            quantity = vals.get('quantity', 1.0)
            card_id = vals.get('card_id')
            uom_id = vals.get('uom_id')
            lot_id = vals.get('lot_id')
            
            if not product_id or not card_id:
                raise UserError("Product and Card are required")
            
            product = self.env['product.product'].browse(product_id)
            card = self.env['user.card'].browse(card_id)
            
            # Check stock availability
            if product.qty_available < quantity:
                raise UserError("Not enough stock for product %s. Available: %s, Requested: %s" % (product.name, product.qty_available, quantity))
            
            # Create picking to move product to location_customer
            picking_type = self.env.ref('stock.picking_type_out')
            source_location = picking_type.default_location_src_id
            dest_location = self.env.ref('stock.stock_location_customers')
            
            picking = self.env['stock.picking'].create({
                'picking_type_id': picking_type.id,
                'location_id': source_location.id,
                'location_dest_id': dest_location.id,
                'origin': f'User Card Add: {card.name}',
            })
            
            move = self.env['stock.move'].create({
                'name': f'User Card Add: {card.name}',
                'product_id': product.id,
                'product_uom_qty': quantity,
                'product_uom': uom_id,
                'picking_id': picking.id,
                'location_id': source_location.id,
                'location_dest_id': dest_location.id,
            })
            
            move_line = self.env['stock.move.line'].create({
                'move_id': move.id,
                'product_id': product.id,
                'product_uom_id': uom_id,
                'location_id': source_location.id,
                'location_dest_id': dest_location.id,
                'quantity': quantity,
            })
            
            # For serialized products, assign a specific lot
            assigned_lot = None
            # if product.tracking == 'serial':
            #     quants = self.env['stock.quant'].search([
            #         ('product_id', '=', product.id),
            #         ('location_id.usage', '=', 'internal'),
            #         ('quantity', '>', 0),
            #         ('lot_id', '!=', False)
            #     ])
            #     available_quants = quants.filtered(lambda q: q.quantity - q.reserved_quantity > 0)
            #     if not available_quants:
            #         raise UserError("No available serials for product %s" % product.name)
            #     assigned_lot = available_quants[0].lot_id
            #     move_line.lot_id = assigned_lot.id

            if product.tracking == 'serial':
                if not lot_id:
                    raise UserError("You did not assign a serial number for product %s" % product.name)
                available_lots = self._get_available_lots(product, lot_id)
                if not available_lots:
                    lot_name = self.env['stock.lot'].browse(lot_id).name
                    raise UserError("Serial number %s not available for product %s" % (lot_name, product.name))

                assigned_lot = available_lots.filtered(lambda l: l.id == lot_id)[:1]
                if not assigned_lot:
                    lot_name = self.env['stock.lot'].browse(lot_id).name
                    raise UserError("Serial number %s not available for product %s" % (lot_name, product.name))
                assigned_lot = assigned_lot[0]
                move_line.lot_id = assigned_lot.id
                vals['lot_id'] = assigned_lot.id
                vals['serial_line_ids'] = [(0, 0, {
                    'lot_id': assigned_lot.id,
                    'specification': assigned_lot.product_id.description or ''
                })]
            
            picking.action_confirm()
            picking.action_assign()
            move.quantity = quantity
            picking.button_validate()
            
            # Check for existing line with same product, but only if not serialized
            existing_line = self.env['user.card.product.line']
            if product.tracking != 'serial':
                existing_line = card.property_ids.filtered(lambda l: l.product_id.id == product_id)
            
            if existing_line:
                # Merge: add quantity to existing line and mark as issued
                existing_line.write({'quantity': existing_line.quantity + quantity, 'issued': True})
                lines |= existing_line
            else:
                # Create new line and mark as issued
                vals['issued'] = True
                new_line = super(UserCardProductLine, self).create([vals])
                lines |= new_line
                
                # For serialized products, the serial line is already created via vals
        
        return lines

    def action_transfer(self, dest_card, quantity=None):
        """Transfer this line to another user card.

        :param recordset dest_card: Destination user.card record.
        :param float quantity: Optional quantity for non-serialized products.
        :return: recordset of destination lines updated or created.
        """
        if not dest_card:
            raise UserError(_("Destination card is required to transfer products."))

        dest_card = dest_card.sudo()
        transferred_lines = self.env['user.card.product.line']
        for line in self.sudo():
            product = line.product_id
            if not product:
                raise UserError(_("Cannot transfer a line without a product."))

            if product.tracking == 'serial':
                lot = line.lot_id or line.serial_line_ids[:1].lot_id
                if not lot:
                    raise UserError(_("Serialized line for product %s is missing a serial number."))

                vals = {
                    'card_id': dest_card.id,
                    'product_id': product.id,
                    'quantity': 1.0,
                    'uom_id': line.uom_id.id,
                    'lot_id': lot.id,
                    'product_code': line.product_code,
                    'issued': True,
                    'status': 'onhand',
                }
                if line.serial_line_ids:
                    vals['serial_line_ids'] = [(0, 0, {
                        'lot_id': serial.lot_id.id,
                        'specification': serial.specification or '',
                    }) for serial in line.serial_line_ids]
                else:
                    vals['serial_line_ids'] = [(0, 0, {
                        'lot_id': lot.id,
                        'specification': lot.product_id.description or '',
                    })]

                new_line = super(UserCardProductLine, self.sudo()).create([vals])
                transferred_lines |= new_line
                line.unlink()
            else:
                transfer_qty = quantity if quantity is not None else line.quantity
                if float_compare(transfer_qty, 0.0, precision_rounding=line.uom_id.rounding) <= 0:
                    raise UserError(_("Transfer quantity must be greater than zero for product %s.") % product.display_name)
                if float_compare(transfer_qty, line.quantity, precision_rounding=line.uom_id.rounding) > 0:
                    raise UserError(_("Transfer quantity (%s) exceeds available quantity (%s) for product %s.") % (
                        transfer_qty, line.quantity, product.display_name
                    ))

                dest_line = dest_card.property_ids.filtered(lambda l: l.product_id.id == product.id and not l.lot_id)[:1]
                if dest_line:
                    dest_line.sudo().write({'quantity': dest_line.quantity + transfer_qty})
                    transferred_lines |= dest_line
                else:
                    vals = {
                        'card_id': dest_card.id,
                        'product_id': product.id,
                        'quantity': transfer_qty,
                        'uom_id': line.uom_id.id,
                        'product_code': line.product_code,
                        'issued': True,
                        'status': 'onhand',
                    }
                    new_line = super(UserCardProductLine, self.sudo()).create([vals])
                    transferred_lines |= new_line

                remaining_qty = line.quantity - transfer_qty
                if float_compare(remaining_qty, 0.0, precision_rounding=line.uom_id.rounding) <= 0:
                    line.unlink()
                else:
                    line.write({'quantity': remaining_qty})

        return transferred_lines

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if not self:
            return

        self.ensure_one()

        if not self.product_id:
            self.lot_id = False
            return {'domain': {'lot_id': [('id', '=', 0)]}}

        if self.product_id.tracking != 'serial':
            self.lot_id = False
            return {'domain': {'lot_id': [('id', '=', 0)]}}

        available_lots = self._get_available_lots(self.product_id)
        lot_ids = available_lots.ids

        if self.lot_id and self.lot_id.id not in lot_ids:
            self.lot_id = False

        if not lot_ids:
            return {'domain': {'lot_id': [('id', '=', 0)]}}

        return {'domain': {'lot_id': [('id', 'in', lot_ids)]}}

    @api.model
    def _get_available_lots(self, product, preferred_lot_id=None):
        StockLot = self.env['stock.lot']
        if not product or product.tracking != 'serial':
            return StockLot

        domain = [
            ('product_id', '=', product.id),
            ('location_id.usage', '=', 'internal'),
            ('quantity', '>', 0),
            ('lot_id', '!=', False)
        ]
        if preferred_lot_id:
            domain.append(('lot_id', '=', preferred_lot_id))

        quants = self.env['stock.quant'].search(domain)
        available_quants = quants.filtered(lambda q: (q.quantity - q.reserved_quantity) > 0 and q.lot_id)

        if not available_quants:
            return StockLot

        pending_domain = [
            ('product_id', '=', product.id),
            ('location_id.usage', '=', 'internal'),
            ('lot_id', '!=', False),
            ('state', 'not in', ['done', 'cancel']),
            ('move_id.state', 'not in', ['done', 'cancel'])
        ]
        if preferred_lot_id:
            pending_domain.append(('lot_id', '=', preferred_lot_id))

        pending_moves = self.env['stock.move.line'].search(pending_domain)
        assigned_lot_ids = set(pending_moves.mapped('lot_id').ids)

        final_quants = available_quants.filtered(lambda q: q.lot_id.id not in assigned_lot_ids)

        if preferred_lot_id:
            preferred = final_quants.filtered(lambda q: q.lot_id.id == preferred_lot_id)
            if preferred:
                return preferred.mapped('lot_id')
            return StockLot

        return final_quants.mapped('lot_id')

    def write(self, vals):
        res = super(UserCardProductLine, self).write(vals)

        if 'lot_id' in vals:
            serial_line_env = self.env['user.card.product.line.serial']
            for line in self:
                if line.product_id.tracking == 'serial':
                    available_lots = line._get_available_lots(line.product_id, line.lot_id.id if line.lot_id else None)
                    if line.lot_id and line.lot_id not in available_lots:
                        raise UserError(_(
                            "Serial number %s is no longer available for product %s"
                        ) % (line.lot_id.display_name, line.product_id.display_name))
                    line.serial_line_ids.unlink()
                    if line.lot_id:
                        serial_line_env.create({
                            'line_id': line.id,
                            'lot_id': line.lot_id.id,
                            'specification': line.lot_id.product_id.description or ''
                        })
                else:
                    line.serial_line_ids.unlink()

        return res

    # @api.model
    # def write(self, vals):
    #     for rec in self:
    #         if rec.issued and any(key in vals for key in ['product_id', 'quantity', 'uom_id', 'serial_no', 'specification', 'product_code']):
    #             raise UserError("Cannot modify an issued product line.")
    #     return super(UserCardProductLine, self).write(vals)

    

class UserCardProduct(models.Model):
    _inherit = 'product.template'

    is_user_card_product = fields.Boolean(string='Is User Card Product', default=False)
    need_ceo_approval_for_requisition = fields.Boolean(string='Needs CEO Approval for Requisition', default=False)


class UserCardProductLineSerial(models.Model):
    _name = 'user.card.product.line.serial'
    _description = 'User Card Product Line Serial'

    line_id = fields.Many2one(
        'user.card.product.line',
        string='Product Line',
        required=True,
        ondelete='cascade'
    )
    lot_id = fields.Many2one(
        'stock.lot',
        string='Serial/Lot Number',
        required=True,
        domain="[('product_id', '=', parent.product_id)]"
    )
    specification = fields.Char(string='Specification')

    @api.onchange('lot_id')
    def _onchange_lot_id(self):
        if self.lot_id:
            # Set specification from lot's product description if available
            self.specification = self.lot_id.product_id.description or ''
