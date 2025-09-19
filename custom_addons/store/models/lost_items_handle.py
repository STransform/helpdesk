from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class LostItemsHandle(models.Model):
    _name = 'lost.items.handle'
    _description = 'Lost Items Handle'
    # i want to log the user who created the record and all the changes made to the record
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'

    name = fields.Char(string='Reference', required=True)
    lost_item_id = fields.Many2one('lost.items', string='Reference Lost Items', required=True, readonly=True)
    employee_id = fields.Many2one('hr.employee', string='Employee',  readonly=True)
    department_id = fields.Many2one('hr.department', string='Department',  readonly=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', readonly=True)
    lost_item_handle_line_ids = fields.One2many('lost.items.line.handle', 'lost_item_handle_id', string='Lost Items Lines', required=True,  readonly=True)
    reason = fields.Text(string='Source', required=True,  readonly=True)
    state = fields.Selection([
        ('unpaid', 'Unpaid'),
        ('paid', 'Paid'),
    ], string='Status', readonly=True, copy=False, index=True, default='unpaid')
    category = fields.Selection([
        ('fixed', 'Fixed'),
        ('nonfixed', 'Non-Fixed'),
    ], string='Category', default="fixed", required=True,  readonly=True)
    # employee_id = fields.Many2one('hr.employee', string='Requestor',  readonly=True)



    @api.model
    def send_notification(self, message, user, title, model,res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    def action_make_request(self):
        for record in self:
            record.state = 'requested'
            service_manager = record.manager_id.user_id
            title = "Lost Item Registration arrived"
            message = f"{record.name} Requested some products"
            self.send_notification(message, service_manager, title, model = self._name, res_id = self.id)



    def action_dept_approve(self):
        for record in self:
        
            record.state = 'paid'
            service_manager = record.employee_id.user_id
            title = "Lost Item Marked As paid"
            message = f"The lost Item on you marked as paid"
            self.send_notification(message, service_manager, title, model = self._name, res_id = self.id)
            
            # Delete items from user card and increase on-hand
            for line in record.lost_item_handle_line_ids:
                # Find user card
                user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                if user_card:
                    # Find and update the product line in user card
                    product_line = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id)
                    if product_line:
                        # Assuming only one line per product, deduct quantity
                        product_line[0].quantity -= line.quantity_lost
                        if product_line[0].quantity <= 0:
                            product_line[0].unlink()

                # Increase on-hand quantity using proper stock.quant method
                warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
                if warehouse:
                    stock_location = warehouse.lot_stock_id
                    self.env['stock.quant']._update_available_quantity(
                        line.product_id, 
                        stock_location, 
                        line.quantity_lost
                    )



    def action_dept_refuse(self):
        for record in self:
            record.state = 'unpaid'
            service_manager = record.employee_id.user_id
            title = "Lost Item Marked Back as Upaid"
            message = f"The lost Item on you marked as Unpaid"
            self.send_notification(message, service_manager, title, model = self._name, res_id = self.id)



class LostItemsLineHandle(models.Model):
    _name = 'lost.items.line.handle'
    _description = 'lost items Line'

    lost_item_handle_id = fields.Many2one(
        'lost.items.handle',
        string='Lost Item Handle Reference',
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        required=True
    )
    price_unit = fields.Float(related='product_id.lst_price', string="Price", readonly=True)
    quantity_lost = fields.Float(string='Quantity Lost', default=1.0,required=True)
    total_price = fields.Float(
        string='Total Price',
        compute='_compute_total_price',
        store=True
    )
    quantity_lost = fields.Float(
        string='Quantity',
        required=True
    )
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measurements')
    
    @api.depends('quantity_lost', 'price_unit')
    def _compute_total_price(self):
        for rec in self:
            rec.total_price = rec.quantity_lost * rec.price_unit