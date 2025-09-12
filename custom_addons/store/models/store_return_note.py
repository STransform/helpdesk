from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.exceptions import UserError, ValidationError
from odoo.tools import formatLang
from datetime import datetime
import pytz
import logging

class StoreReturnNote(models.Model):
    _name = 'store.return.note'
    _description = 'Store Return Note'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'
    # for reporting header ,we need title,and document number
    title = fields.Char(string="Title", required=True, tracking=True, default="STORE RETURN", readonly=True)
    document_no = fields.Char(
        string="Document No", default="OSPM/PUR/OF/009", tracking=True
    )
    name = fields.Char(string='Reference', readonly=True, default='New', copy=False)
    date = fields.Datetime(string='Date', default=fields.Datetime.now(), readonly=True, required=True)
    department_id = fields.Many2one('hr.department', string='Department', readonly=True,
        default=lambda self: self._default_department_id())
    employee_id = fields.Many2one('hr.employee', string="From Employee", readonly=True, default=lambda self: self._get_employee(), required=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', related='employee_id.parent_id', store=True)
    reason_for_return = fields.Text(string='Reason')
    # siv_no = fields.Char(string='SIV No.', help='Stock Issue Voucher Number')
    return_by = fields.Many2one('res.users', string="Returned By", default=lambda self: self.env.user, readonly=True)
    line_ids = fields.One2many('store.return.note.line', 'srn_id', string='Return Lines', required=True)
    is_director = fields.Boolean(string="Is Director", compute="_compute_is_director", store=False)
    is_store_head = fields.Boolean(string="Is store", compute="_compute_is_store_head", store=False)
    is_store_keeper = fields.Boolean(string="Is store", compute="_compute_is_store_keeper", store=False)
    refusal_reason_director = fields.Text("Refusal Reason Director")
    refusal_reason_store_head = fields.Text("Refusal Reason  Store head")
    receiver=fields.Many2one('hr.employee', string="Receiver")
    is_creator = fields.Boolean(compute='_check_is_creator', store=False)
    is_receiver = fields.Boolean(compute='_check_is_receiver', store=False)
    director = fields.Many2one('hr.employee', string="Director")
    store_head = fields.Many2one('hr.employee', string="Store head")
    director_approved_date = fields.Datetime(string="Director Approved Date", readonly=True,tracking=True)
    store_head_approved_date = fields.Datetime(string="Store head Approved Date", readonly=True,tracking=True)
    store_keeper_receive_date = fields.Datetime(string="Store keeper receive Date", readonly=True,tracking=True)
    is_manager = fields.Boolean(compute='_compute_is_manager', store=False)
    # refusal_reason_is_visible = fields.Boolean(string="Refusal Reason Visible")
    refusal_reason_director_is_visible = fields.Boolean(string="Refusal Reason Is Visible",compute='_compute_refusal_reason_director_is_visible',store=False)
    refusal_reason_store_head_is_visible = fields.Boolean(string="Refusal Reason Is Visible",compute='_compute_refusal_reason_store_head_is_visible',store=False)
    allowed_product_ids = fields.Many2many('product.product', string="Allowed Products", compute="_compute_allowed_products", store=False)  # store=False Computed dynamically, no need to store 
    state_by_director = fields.Selection([
        ('draft', "Draft"),
        ('submitted', 'Submitted'),
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('refused', 'Refused'),
    ], default='draft', string="Director", tracking=True)
    state_by_store_head = fields.Selection([
        ('draft', "Draft"),
        ('submitted', 'Submitted'),
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('refused', 'Refused'),
    ], default='draft', string="Store head", tracking=True)
    
    combined_state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('received', 'Received'),	
        ('refused', 'Refused'),       
        ], string="State", default='draft', compute='_compute_combined_state', store=True)
    received_by = fields.Many2one('res.users', string='Received By', readonly=True)
    receive_status = fields.Selection([(
        'pending', 'Pending'), 
        ('received', 'Received')
        ],string='Receive Status', default='pending',tracking=True )
    date_formatted = fields.Char(string="Request Date",compute="_compute_date_formatted",store=True,)
    def _check_is_creator(self):
        for record in self:
            if record.create_uid:
                record.is_creator = record.create_uid.id == self.env.user.id
            else:
                record.is_creator = False
    @api.depends_context('uid')
    def _compute_is_director(self):
        for record in self:
            record.is_director = self.env.user.has_group("group_director")
    @api.depends_context('uid')
    def _compute_is_store_head(self):
        for record in self:
            record.is_store_head = self.env.user.has_group("group_store_head")
    @api.depends_context('uid')
    def _compute_is_store_keeper(self):
        for record in self:
            record.is_store_keeper = self.env.user.has_group("store.group_stock_keeper")
    @api.depends('return_by')
    def _compute_allowed_products(self):
        for record in self:
            # Find the employee linked to the user
            employee = self.env['hr.employee'].search([('user_id', '=', record.return_by.id)], limit=1)
            if employee:
                # Find the user card linked to the employee
                user_card = self.env['user.card'].search([('employee_id', '=', employee.id)], limit=1)
                if user_card:
                    # Populate with products from the user card
                    record.allowed_product_ids = user_card.property_ids.mapped('product_id')
                else:
                    record.allowed_product_ids = False  # No user card, no products
            else:
                record.allowed_product_ids = False  # No employee, no products
    @api.depends('manager_id')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = record.manager_id.user_id.id == self.env.uid if record.manager_id and record.manager_id.user_id else False
    def _compute_refusal_reason_director_is_visible(self):
        for record in self:
            record.refusal_reason_director_is_visible = bool(record.refusal_reason_director)
    def _compute_refusal_reason_store_head_is_visible(self):
        for record in self:
            record.refusal_reason_store_head_is_visible = bool(record.refusal_reason_store_head)
    # def _compute_refusal_reason_is_visible(self):
    #     for record in self:
    #         record.refusal_reason_store_head_is_visible = bool(record.refusal_reason_store_head)
    def _get_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('store.return.note') or 'New'
        records = super(StoreReturnNote, self).create(vals_list)
        for record in records:
            # Send notification to Director
            director = self.env.ref("group_director").users
            title = "Return Requested"
            message = f"A return request for the product has been created."
            for user in director:
                self.send_notification(message, user, title, model=self._name, res_id=record.id)
                user.notify_success(title=title, message=message)
        return records
        
    @api.model
    def _default_department_id(self):
        """Fetch the department of the logged-in user"""
        employee = self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
        return employee.department_id.id if employee else False
    
    @api.model
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })
    
    # to make Return date string format
    @api.depends('date')
    def _compute_date_formatted(self):
        eat_tz = pytz.timezone('Africa/Nairobi')
        for record in self:
            if record.date:
                # Convert the date to a datetime object at midnight (00:00:00)
                dt_value = datetime.combine(record.date, datetime.min.time())
                # Localize the datetime object to UTC
                utc_dt = pytz.utc.localize(dt_value)
                # Convert the UTC datetime to the EAT timezone
                eat_dt = utc_dt.astimezone(eat_tz)
                # Format the datetime as a string
                formatted_date = eat_dt.strftime("%B %-d, %Y %I:%M %p")  # Example: March 16, 2025 03:00 AM
                record.date_formatted = formatted_date
            else:
                record.date_formatted = "N/A"
    
    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('store.return.note') or 'New'
        record = super(StoreReturnNote, self).create(vals)
        
        # Send notification to Director
        director = self.env.ref("group_director").users
        title = "Return Requested"
        message = f"A return request for the product has been created."
        for user in director:
            self.send_notification(message, user, title, model=self._name, res_id=record.id)
            user.notify_success(title=title, message=message)
        
        # Send notification to the immediate manager
        employee = self.env['hr.employee'].search([('user_id', '=', record.create_uid.id)], limit=1)
        if employee and employee.parent_id:  # parent_id is the manager in Odoo HR
            manager = employee.parent_id.user_id  # Get the user linked to the manager
            if manager:
                manager_title = "New Return Request Submitted"
                manager_message = f"A return request ({record.name}) has been created by {employee.name} in your department."
                self.send_notification(manager_message, manager, manager_title, model=self._name, res_id=record.id)
                manager.notify_success(title=manager_title, message=manager_message)
        
        return record
    # Update combined_state computation
    @api.depends('state_by_store_head', 'state_by_director', 'receive_status')
    def _compute_combined_state(self):
        for record in self:
            if record.receive_status == 'received':
                record.combined_state = 'received'
            elif 'refused' in [record.state_by_store_head, record.state_by_director]:
                record.combined_state = 'refused'
            elif all(combined_state == 'draft' for combined_state in [record.state_by_store_head, record.state_by_director]):
                record.combined_state = 'draft'
            elif all(combined_state == 'approved' for combined_state in [record.state_by_store_head, record.state_by_director]):
                record.combined_state = 'approved'
            else:
                record.combined_state = 'pending'
   
    def action_approve_director(self):
        for record in self:
            if not record.manager_id or not record.manager_id.user_id:
                raise UserError(_("No manager assigned to the source employee's department."))
            if self.env.user != record.manager_id.user_id:
                raise UserError(_("You are not the manager for this employee's department."))
            if record.state_by_director != 'submitted':
                raise UserError(_("Director can only approve from Submitted state"))
            record.write({
                'state_by_director': 'approved',
                'state_by_store_head': 'submitted',
                'director': self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1),
                'director_approved_date': fields.Datetime.now()
            })
            store_heads = self.env.ref("group_store_head").users
            title = "Transfer Approved by Director"
            message = f"Store return request has been approved by Director and is pending your approval."
            for user in store_heads:
                if user:
                    record.send_notification(message, user, title, record._name, record.id)
                    user.notify_success(title=title, message=message)
                    
    def action_approve_store_head(self):
        for record in self:
            record.state_by_store_head = 'approved'
            self.store_head_approved_date = fields.Datetime.now()
            self.store_head = self.env.user.employee_id
            store_keeper = self.env.ref("store.group_stock_keeper").users
            title = "Store return approved"
            message = f"Return has been approved by the Store head!."
            for user in store_keeper:
                self.send_notification(message, user, title, model=self._name, res_id=record.id)
                user.notify_success(title=title, message=message)
            self.env.user.notify_success("Return approved by Store Head")
    # action_reject_director
    def action_reject_director(self):
        title = "Return Rejected"
        message = "Return has been rejected by Director."
        self.send_notification(message, self.create_uid, title, model=self._name, res_id=self.id)
        self.create_uid.notify_info(title=title, message=message)
        return {
            'type': 'ir.actions.act_window',
            'name': 'Refuse Request',
            'res_model': 'store.return.note.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_model': self._name,
                'active_id': self.id,
                'is_director': True,
                'is_store_head': False,
            },
        }

        
     # action_reject_store_head
    def action_reject_store_head(self):
        title = "Return Rejected"
        message = "Return has been rejected by the Store head!."
        self.send_notification(message, self.create_uid, title, model=self._name, res_id=self.id)
        self.create_uid.notify_info(title=title, message=message)
        return {
            'type': 'ir.actions.act_window',
            'name': 'Refuse Request',
            'res_model': 'store.return.note.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_model': self._name,
                'active_id': self.id,
                'is_director': False,
                'is_store_head': True,
            },
        }
    def _check_is_receiver(self):
        for record in self:
            record.is_receiver = self.env.user.has_group("store.group_stock_keeper")        
    def action_receive(self):
        self.ensure_one()
        if self.combined_state != 'approved':
            raise UserError(_("The Return product request has not been approved yet."))
        if not self.env.user.has_group('store.group_stock_keeper'):
            raise UserError(_("Only the store keeper can receive the Return product request."))
        # Update the receive status, receiver, and store keeper receive date
        self.write({
            'receive_status': 'received',
            'received_by': self.env.user.id,
            'store_keeper_receive_date': fields.Datetime.now(),
            'receiver': self.env.user.employee_id.id,  # receiver is the employee linked to the current user
        })
        title = "Return Received"
        message = f"The Return product request has been received by the store keeper."
        self.send_notification(message, self.create_uid, title, model=self._name, res_id=self.id)
        self.create_uid.notify_success(title=title, message=message)
        return {
            'type': 'ir.actions.act_window',
            'name': 'Receive Return - Select Location',
            'res_model': 'store.return.receive.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_return_id': self.id,
            },
        }
    def action_storekeeper_reject(self):
        """Storekeeper rejects the return"""
        if not self.env.user.has_group('store_return_management.group_store_return_storekeeper'):
            raise UserError(_('Only storekeepers can reject this.'))
        self.combined_state = 'reject'
    
    # action_submit
    def action_submit(self):
        for record in self:
            if record.combined_state != 'draft':
                raise UserError(_("The transfer request can only be submitted from Draft state."))
            if not record.manager_id or not record.manager_id.user_id:
                raise UserError(_("Your department doesn't have a manager. Please contact the administrator."))
            record.write({
                'state_by_director': 'submitted',
                'combined_state': 'pending',
                'state_by_store_head': 'draft',
            })
            manager_user = record.manager_id.user_id
            title = "Store return requested"
            message = f"A Sore return request has been submitted."
            record.send_notification(message, manager_user, title, record._name, record.id)
            manager_user.notify_success(title=title, message=message)
            record.env.user.notify_success("Store return request submitted successfully.")
    # reset_to_draft method for both director and store head,when they made rejection
    def reset_to_draft(self):
        if self.env.user != self.create_uid:
            raise UserError(_("Only the creator can reset to draft."))
        self.write({
            'state_by_director': 'draft',
            'state_by_store_head': 'draft',
        })
    
    
class StoreReturnNoteLine(models.Model):
    _name = 'store.return.note.line'
    _description = 'Store Return Note Line'

    srn_id = fields.Many2one('store.return.note', string='Store Return Note', required=True, ondelete='cascade')
    item_no = fields.Char(string='Item No.', required=True,)
    product_id = fields.Many2one('product.product', string='Product', required=True)
    description = fields.Text(string='Description')
    uom_id = fields.Many2one('uom.uom', string='Unit')
    quantity_returned = fields.Float(string='Quantity Returned', required=True)
    parent_combined_state = fields.Selection(related='srn_id.combined_state', string='Parent Combined State', readonly=True )
    allowed_product_ids = fields.Many2many( 'product.product', string="Allowed Products", compute="_compute_allowed_products", store=False)
   
    @api.constrains('quantity_returned')
    def _check_quantity_returned(self):
        for record in self:
            if record.quantity_returned <= 0:
                raise ValidationError("The quantity returned must be greater than zero.")
    
    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id and self.srn_id:
            employee = self.env['hr.employee'].search([('user_id', '=', self.srn_id.return_by.id)], limit=1)
            if employee:
                user_card = self.env['user.card'].search([('employee_id', '=', employee.id)], limit=1)
                if user_card:
                    property_line = user_card.property_ids.filtered(lambda p: p.product_id == self.product_id)
                    if property_line and self.quantity_returned > property_line[0].quantity:
                        self.quantity_returned = property_line[0].quantity
                        return {
                            'warning': {
                                'title': "Warning",
                                'message': f"Quantity cannot exceed {property_line[0].quantity} for {self.product_id.name}."
                            }
                        }
                        
    @api.depends('srn_id')
    def _compute_allowed_products(self):
        for line in self:
            if line.srn_id:
                line.allowed_product_ids = line.srn_id.allowed_product_ids
            else:
                line.allowed_product_ids = False
    # Onchange method with ValidationError
    @api.onchange('product_id', 'quantity_returned')
    def _onchange_quantity_returned(self):
        if self.product_id and self.srn_id and self.quantity_returned:
            employee = self.env['hr.employee'].search([('user_id', '=', self.srn_id.return_by.id)], limit=1)
            if not employee:
                raise ValidationError(_("No employee found for the returning user."))
            user_card = self.env['user.card'].search([('employee_id', '=', employee.id)], limit=1)
            if not user_card:
                raise ValidationError(_("No user card found for the employee."))
            property_line = user_card.property_ids.filtered(lambda p: p.product_id == self.product_id)
            if not property_line:
                raise ValidationError(
                    _("Product %s is not available in the user's card.") % self.product_id.name
                )
            available_quantity = property_line[0].quantity
            if self.quantity_returned > available_quantity:
                raise ValidationError(
                    _("Quantity cannot exceed %s for %s. Please adjust the quantity.") % 
                    (available_quantity, self.product_id.name)
                )
            if self.quantity_returned <= 0:
                raise ValidationError("The quantity returned must be greater than zero.")
    # Constraint validation on save
    @api.constrains('quantity_returned', 'product_id')
    def _check_quantity_returned(self):
        for record in self:
            if record.quantity_returned <= 0:
                raise ValidationError(_("The quantity returned must be greater than zero."))
            # Fetch employee and user's card
            employee = self.env['hr.employee'].search([('user_id', '=', record.srn_id.return_by.id)], limit=1)
            if not employee:
                raise ValidationError(_("No employee found for the returning user."))
            user_card = self.env['user.card'].search([('employee_id', '=', employee.id)], limit=1)
            if not user_card:
                raise ValidationError(_("No user card found for the employee."))
            # Check available quantity in user's card
            property_line = user_card.property_ids.filtered(lambda p: p.product_id == record.product_id)
            if not property_line:
                raise ValidationError(
                    _("Product %s is not available in the user's card.") % record.product_id.name
                )
            available_quantity = property_line[0].quantity
            if record.quantity_returned > available_quantity:
                raise ValidationError(
                    _("You cannot return more than the available quantity (%s) for product %s.") % 
                    (available_quantity, record.product_id.name)
                )