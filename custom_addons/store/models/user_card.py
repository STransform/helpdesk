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
    can_manage_card = fields.Boolean(string='Can Manage Card', compute='_compute_can_manage_card')
    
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
            product_ids = rec.property_ids.mapped('product_id')
            if len(product_ids) != len(rec.property_ids):
                raise UserError("Duplicate products are not allowed")

    def _compute_can_manage_card(self):
        has_group = self.env.user.has_group('stock.group_stock_manager')
        for record in self:
            record.can_manage_card = has_group



class UserCardProductLine(models.Model):
    _name = 'user.card.product.line'
    _description = 'User Card Product Line'
    _rec_name = 'serial_no'

    card_id = fields.Many2one('user.card', string='User Card', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Product', required=True)
    quantity = fields.Float(string='Quantity', required=True, default=1.0)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', required=True)
    serial_no = fields.Char(string='Serial No')
    specification = fields.Char(string='Specification')
    product_code = fields.Char(string='Product Code')
    unit_price = fields.Float(related='product_id.lst_price', string="Unit Price", readonly=True)
    

    total_price = fields.Float(
        string='Total Price',
        # compute='_compute_total_price',
        store=True
    )
    status = fields.Selection([
        ('returned', 'Returned'),
        ('Partially', 'Partially Returned'),
        ('good', 'Good'),
        ('damaged', 'Damaged'),
        ('lost', 'Lost'), 
        ('onhand', 'On Hand')
    ], string='Status', default='onhand')

    # @api.onchange('unit_price', 'quantity')
    # def _compute_total_price(self):
    #     for rec in self:
    #         rec.total_price = rec.unit_price * rec.quantity

    # qunaity must be greater than zero
    @api.constrains('quantity')
    def _check_quantity(self):
        for rec in self:
            if rec.quantity < 0:
                raise UserError("Quantity must be greater than zero")


class UserCardProduct(models.Model):
    _inherit = 'product.template'

    is_user_card_product = fields.Boolean(string='Is User Card Product', default=False)
