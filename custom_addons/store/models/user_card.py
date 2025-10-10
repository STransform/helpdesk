from odoo import models, fields, api, _
from odoo.exceptions import UserError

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

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    property_ids = fields.One2many('user.card.product.line', 'card_id', string='Properties')
    department_id = fields.Many2one('hr.department', string='Department', related='employee_id.department_id', store=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', related='employee_id.parent_id', store=True)
    # Related field to fetch profile picture
    employee_image = fields.Binary(string='Employee Image', related='employee_id.image_1920')
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('issued', 'Issued')
    ], string='Status', default='draft', readonly=True)
    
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
        for rec in self:
            if not rec.property_ids:
                raise UserError("There must be atleast one property")

            # check if the line is unique 
            # product_ids = rec.property_ids.mapped('product_id')
            # if len(product_ids) != len(rec.property_ids):
            #     raise UserError("Duplicate products are not allowed")

    def action_issue_products(self):
        for record in self:
            unissued_lines = record.property_ids.filtered(lambda l: not l.issued)
            if not unissued_lines:
                raise UserError("All products are already issued.")

            # Create and validate stock moves to decrease product quantity
            picking_type = self.env.ref('stock.picking_type_out')
            source_location = picking_type.default_location_src_id
            dest_location = self.env.ref('stock.stock_location_customers')

            picking = self.env['stock.picking'].create({
                'picking_type_id': picking_type.id,
                'location_id': source_location.id,
                'location_dest_id': dest_location.id,
                'origin': record.name,
            })

            for line in unissued_lines:
                move = self.env['stock.move'].create({
                    'name': f'User Card: {record.name}',
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.quantity,
                    'product_uom': line.uom_id.id,
                    'picking_id': picking.id,
                    'location_id': source_location.id,
                    'location_dest_id': dest_location.id,
                })
                
                # For non-serialized products, create a single move line
                self.env['stock.move.line'].create({
                    'move_id': move.id,
                    'product_id': line.product_id.id,
                    'product_uom_id': line.uom_id.id,
                    'location_id': source_location.id,
                    'location_dest_id': dest_location.id,
                    'quantity': line.quantity,
                })
            
            picking.action_confirm()
            picking.action_assign()
            
            # Set the quantity on the move
            for move in picking.move_ids_without_package:
                move.quantity = move.product_uom_qty
            
            picking.button_validate()

            unissued_lines.write({'issued': True})

            # Set state to issued if all lines are issued
            if all(l.issued for l in record.property_ids):
                record.state = 'issued'

        self.env.user.notify_success(
            title=_("Products Issued"),
            message=_("The products have been issued to the employee."),
        )


class UserCardProductLine(models.Model):
    _name = 'user.card.product.line'
    _description = 'User Card Product Line'
    _rec_name = 'serial_no'

    card_id = fields.Many2one('user.card', string='User Card', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Product', required=True)
    quantity = fields.Float(string='Quantity', required=True, default=1.0)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', required=True, default = lambda self: self.env.ref('uom.product_uom_unit').id)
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
    ], string='Status', default='onhand')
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

    @api.depends('serial_line_ids')
    def _compute_serial_info(self):
        for rec in self:
            if rec.serial_line_ids:
                serials = rec.serial_line_ids.mapped('lot_id.name')
                rec.serial_no = ', '.join(serials) if serials else ''
                specs = rec.serial_line_ids.mapped('specification')
                rec.specification = ', '.join(filter(None, specs)) if specs else ''
            else:
                rec.serial_no = ''
                rec.specification = ''

    # qunaity must be greater than zero
    @api.constrains('quantity')
    def _check_quantity(self):
        for rec in self:
            if rec.quantity <= 0:
                raise UserError("Quantity must be greater than zero")
            if rec.is_serialized:
                if rec.quantity != 1:
                    raise UserError("Quantity must be 1 for serialized product %s" % rec.product_id.name)
                if not rec.serial_line_ids:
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
                lot_id = vals.get('lot_id')  # Assuming the serial number ID is passed in vals
                quants = self.env['stock.quant'].search([
                    ('product_id', '=', product.id),
                    ('location_id.usage', '=', 'internal'),
                    ('quantity', '>', 0),
                    ('lot_id', '=', lot_id) if lot_id else ('lot_id', '!=', False)
                ])
                available_quants = quants.filtered(lambda q: q.quantity - q.reserved_quantity >= quantity)
                if not available_quants:
                    raise UserError("Serial number %s not available for product %s" % (vals.get('lot_name', 'Unknown'), product.name))
                assigned_lot = available_quants[0].lot_id
                move_line.lot_id = assigned_lot.id
                # Add serial line to vals
                vals['serial_line_ids'] = [(0, 0, {'lot_id': assigned_lot.id, 'specification': ''})]
            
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
