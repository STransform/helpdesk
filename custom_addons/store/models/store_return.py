from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class StoreReturn(models.Model):
    _name = 'store.return'
    _description = 'Store Return'

    name = fields.Char(string="Return Reference", default="New", readonly=True, copy=False)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, default=lambda self: self._get_employee(), readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', compute='_compute_department_id', store=True)
    manager_id = fields.Many2one(
        'hr.employee', 
        string='Manager', 
        compute="_compute_manager_id",
        store=True
    )
    return_line_ids = fields.One2many('store.return.line', 'return_id', string='Return Lines', required=True)
    reason = fields.Text(string='Reason')
    employee_reject_reason = fields.Text(string='Employee Rejection Reason', readonly=True)
    dept_refusal_reason = fields.Text(string='Department Refusal Reason', readonly=True)
    store_refusal_reason = fields.Text(string='Store Refusal Reason', readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('requested', 'Requested'),
        ('dept_approved', 'Department Approved'),
        ('dept_refused', 'Department Refused'),
        ('store_approved', 'Store Approved'),
        ('store_refused', 'Store Refused'),
        ('received', 'Received'),
        ('rejected', 'Rejected')
    ], string='Status', readonly=True, copy=False, index=True, default='draft')
    is_manager = fields.Boolean(
        string='Is Manager',
        compute='_compute_is_manager',
        store=False
    )
    is_creator = fields.Boolean(string="Is Creator", compute="_compute_is_creator", store=False)
    active = fields.Boolean(string='Active', default=True, copy=False)
    allowed_product_ids = fields.Many2many('product.product', string="Allowed Products", compute="_compute_allowed_products", store=False)

    @api.depends('employee_id')
    def _compute_manager_id(self):
        for rec in self:
            rec.manager_id = rec.employee_id.parent_id if hasattr(rec.employee_id, 'parent_id') else False

    @api.constrains('return_line_ids')
    def _check_return_line_ids(self):
        for rec in self:
            if not rec.return_line_ids:
                raise ValidationError("There must be atleast one return line")
            if rec.return_line_ids.filtered(lambda x: x.quantity_returned <= 0):
                raise ValidationError("Quantity must be greater than zero")

    def _get_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)

    @api.depends('create_uid')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid.id == self.env.user.id

    @api.depends('manager_id')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = record.manager_id.user_id.id == self.env.uid

    @api.depends('employee_id')
    def _compute_department_id(self):
        for record in self:
            record.department_id = record.employee_id.department_id if record.employee_id else False

    @api.depends('employee_id')
    def _compute_allowed_products(self):
        for record in self:
            employee = self.env['hr.employee'].search([('user_id', '=', record.employee_id.user_id.id)], limit=1)
            if employee:
                user_card = self.env['user.card'].search([('employee_id', '=', employee.id)], limit=1)
                if user_card:
                    record.allowed_product_ids = user_card.property_ids.mapped('product_id')
                else:
                    record.allowed_product_ids = False
            else:
                record.allowed_product_ids = False

    @api.model
    def create(self, vals):
        if not vals.get('name'):
            last_record = self.search([], order="id desc", limit=1)
            last_number = 0
            if last_record and last_record.name.startswith('SR'):
                last_number = int(last_record.name[4:])
            new_name = 'SR' + str(last_number + 1).zfill(4)
            vals['name'] = new_name
        return super(StoreReturn, self).create(vals)

    @api.model
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    def action_request(self):
        for record in self:
            record.state = 'requested'
            service_manager = record.manager_id.user_id
            title = "Store Return Requested"
            message = f"{record.employee_id.name} requested to return some products"
            self.send_notification(message, service_manager, title, model=self._name, res_id=self.id)

    def action_dept_approve(self):
        for record in self:
            record.state = 'dept_approved'
            store_keeper = self.env.ref("store.group_stock_keeper").users
            title = "Store Return Approved by Department"
            message = f"Store Return for {record.employee_id.name} has been approved."
            for user in store_keeper:
                self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)

    def action_dept_refuse_wizard(self):
        return {
            'name': 'Department Refusal',
            'type': 'ir.actions.act_window',
            'res_model': 'store.return.dept.refuse.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_return_id': self.id}
        }

    def action_store_approve(self):
        for record in self:
            record.state = 'store_approved'
            title = "Store Return Approved by Store Keeper"
            message = f"Store Return for {record.employee_id.name} has been approved."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)

    def action_store_refuse_wizard(self):
        return {
            'name': 'Store Refusal',
            'type': 'ir.actions.act_window',
            'res_model': 'store.return.store.refuse.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_return_id': self.id}
        }

    def action_receive(self):
        for record in self:
            record.state = 'received'
            title = "Store Return Received by Employee"
            message = f"You have received the store return."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)

            # Delete items from user card and increase on-hand
            for line in record.return_line_ids:
                # Find user card
                user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                if user_card:
                    # Find and update the product line in user card
                    product_line = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id)
                    if product_line:
                        # Assuming only one line per product, deduct quantity
                        product_line[0].quantity -= line.quantity_returned
                        if product_line[0].quantity <= 0:
                            product_line[0].unlink()

                # Increase on-hand quantity
                line.product_id.qty_available += line.quantity_returned

    def action_reject_wizard(self):
        return {
            'name': 'Reject Return',
            'type': 'ir.actions.act_window',
            'res_model': 'store.return.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_return_id': self.id}
        }

    def action_set_to_draft(self):
        for record in self:
            if record.state in ['dept_refused', 'store_refused']:
                record.state = 'draft'
                if record.state == 'dept_refused':
                    record.dept_refusal_reason = False
                elif record.state == 'store_refused':
                    record.store_refusal_reason = False


class StoreReturnLine(models.Model):
    _name = 'store.return.line'
    _description = 'Store Return Line'

    return_id = fields.Many2one(
        'store.return',
        string='Return Reference',
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )
    product_id = fields.Many2one('product.product', string='Product', required=True)
    allowed_product_ids = fields.Many2many( 'product.product', string="Allowed Products", compute="_compute_allowed_products", store=False)
   
    quantity_returned = fields.Float(string='Quantity Returned', default=1.0,required=True)
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measurements', default=lambda self: self.env.ref('uom.product_uom_unit').id)
    available_in_card = fields.Float(string='Available in Card', compute='_compute_available_in_card', store=False)
    serial_no = fields.Char(string='Serial No')
    specification = fields.Char(string='Specification')
    product_code = fields.Char(string='Product Code', related='product_id.default_code', readonly=True)
    price_unit = fields.Float(related='product_id.lst_price', string="Price", readonly=True)
    parent_state = fields.Selection(related='return_id.state', string='Return State', store=False, readonly=True)


    @api.depends('product_id', 'return_id')
    def _compute_available_in_card(self):
        for rec in self:
            if rec.return_id and rec.return_id.employee_id:
                user_card = self.env['user.card'].search([('employee_id', '=', rec.return_id.employee_id.id)], limit=1)
                if user_card:
                    product_line = user_card.property_ids.filtered(lambda p: p.product_id == rec.product_id)
                    if product_line:
                        rec.available_in_card = product_line[0].quantity
                    else:
                        rec.available_in_card = 0.0
                else:
                    rec.available_in_card = 0.0
            else:
                rec.available_in_card = 0.0

    @api.constrains('product_id', 'quantity_returned')
    def _check_quantity_available(self):
        for rec in self:
            if not rec.product_id or not rec.quantity_returned:
                continue
            if rec.quantity_returned > rec.available_in_card:
                raise ValidationError(_(
                    "The returned quantity (%s) exceeds the available quantity in your card (%s) for product '%s'."
                ) % (
                    rec.quantity_returned,
                    rec.available_in_card,
                    rec.product_id.display_name
                ))

    @api.depends('return_id.employee_id')
    def _compute_allowed_products(self):
        for record in self:
            if record.return_id and record.return_id.employee_id:
                employee = record.return_id.employee_id
                user_card = self.env['user.card'].search([('employee_id', '=', employee.id)], limit=1)
                if user_card:
                    record.allowed_product_ids = user_card.property_ids.mapped('product_id')
                else:
                    record.allowed_product_ids = False
            else:
                record.allowed_product_ids = False


class StoreReturnRejectWizard(models.TransientModel):
    _name = 'store.return.reject.wizard'
    _description = 'Store Return Reject Wizard'

    reject_reason = fields.Text(string='Rejection Reason', required=True)
    return_id = fields.Many2one('store.return', string='Return', required=True)

    def action_reject(self):
        self.return_id.write({
            'state': 'rejected',
            'employee_reject_reason': self.reject_reason
        })


class StoreReturnDeptRefuseWizard(models.TransientModel):
    _name = 'store.return.dept.refuse.wizard'
    _description = 'Store Return Department Refuse Wizard'

    refusal_reason = fields.Text(string='Refusal Reason', required=True)
    return_id = fields.Many2one('store.return', string='Return', required=True)

    def action_refuse(self):
        self.return_id.write({
            'state': 'dept_refused',
            'dept_refusal_reason': self.refusal_reason
        })


class StoreReturnStoreRefuseWizard(models.TransientModel):
    _name = 'store.return.store.refuse.wizard'
    _description = 'Store Return Store Refuse Wizard'

    refusal_reason = fields.Text(string='Refusal Reason', required=True)
    return_id = fields.Many2one('store.return', string='Return', required=True)

    def action_refuse(self):
        self.return_id.write({
            'state': 'store_refused',
            'store_refusal_reason': self.refusal_reason
        })
