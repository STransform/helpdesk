from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import formatLang
from datetime import datetime
import pytz
import logging

_logger = logging.getLogger(__name__)

class StoreToStoreVoucher(models.Model):
    _name = 'store.to.store.voucher'
    _description = 'Fixed Asset Transfer'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(string="Voucher Number", default="OSPM", required=True, readonly=True)
    checked_by = fields.Many2one('res.users', string="Transferred By", default=lambda self: self.env.user, readonly=True)
    transfer_date = fields.Datetime(string='Transfer Date', default=fields.Datetime.now, required=True, readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', related='source_location_id.department_id', store=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', related='source_location_id.parent_id', store=True)
    source_location_id = fields.Many2one('hr.employee', string="From Employee", readonly=True, default=lambda self: self._get_employee(), required=True)
    dest_location_id = fields.Many2one('hr.employee', string="To Employee", required=True)
    line_ids = fields.One2many('store.to.store.voucher.line', 'voucher_id', string='Transfer Lines')
    refusal_reason_store_head = fields.Text("Refusal Reason")
    refusal_reason_director = fields.Text("Refusal Reason Director")
    refusal_reason_director_is_visible = fields.Boolean(compute='_compute_refusal_reason_director_is_visible', store=False)
    refusal_reason_store_head_is_visible = fields.Boolean(compute='_compute_refusal_reason_store_head_is_visible', store=False)
    store_head = fields.Many2one('hr.employee', string="Store Head", readonly=True, tracking=True)
    director = fields.Many2one('hr.employee', string="Director", readonly=True, tracking=True)
    is_director = fields.Boolean(compute="_compute_is_director", store=False)
    is_store_head = fields.Boolean(compute="_compute_is_store_head", store=False)
    is_receiver = fields.Boolean(compute="_compute_is_receiver", store=False)
    store_head_approved_date = fields.Datetime(string="Store Head Approved Date", readonly=True, tracking=True)
    director_approved_date = fields.Datetime(string="Director Approved Date", readonly=True, tracking=True)
    is_creator = fields.Boolean(compute='_check_is_creator', store=False)
    description = fields.Text(string='Description')
    is_manager = fields.Boolean(compute='_compute_is_manager', store=False)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('received', 'Received'),
        ('refused', 'Refused')
    ], string='Status', compute='_compute_combined_state', store=True, default='draft', readonly=True)
    state_by_director = fields.Selection([
        ('draft', "Draft"),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('refused', 'Refused'),
    ], default='draft', string="Director", tracking=True)
    state_by_store_head = fields.Selection([
        ('draft', "Draft"),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('refused', 'Refused'),
    ], default='draft', string="Store Head", tracking=True)
    state_by_receiver = fields.Selection([
        ('draft', "Draft"),
        ('submitted', 'Submitted'),
        ('pending', 'Pending'),
        ('received', 'Received'),
    ], default='pending', string="Receiver", tracking=True)
    transfer_date_formatted = fields.Char(compute="_compute_transfer_date_formatted", string="Date", store=True, tracking=True)
    available_product_ids = fields.Many2many('product.product', compute='_compute_available_products', string='Available Products')

    @api.depends('source_location_id')
    def _compute_available_products(self):
        for voucher in self:
            if voucher.source_location_id:
                user_card = self.env['user.card'].search([('employee_id', '=', voucher.source_location_id.id)], limit=1)
                voucher.available_product_ids = user_card.property_ids.mapped('product_id') if user_card else False
            else:
                voucher.available_product_ids = False

    @api.model
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    @api.depends('manager_id')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = record.manager_id.user_id.id == self.env.uid if record.manager_id and record.manager_id.user_id else False

    @api.depends('state_by_store_head', 'state_by_director', 'state_by_receiver')
    def _compute_combined_state(self):
        for record in self:
            if 'refused' in [record.state_by_store_head, record.state_by_director]:
                record.state = 'refused'
            elif record.state_by_director == 'draft' and record.state_by_store_head == 'draft':
                record.state = 'draft'
            elif record.state_by_director == 'approved' and record.state_by_store_head == 'approved':
                if record.state_by_receiver == 'received':
                    record.state = 'received'
                else:
                    record.state = 'approved'
            else:
                record.state = 'pending'

    @api.depends('dest_location_id')
    def _compute_is_receiver(self):
        for record in self:
            record.is_receiver = False
            if not record.dest_location_id:
                _logger.warning(f"Voucher {record.name}: No dest_location_id set")
                continue
            if not record.dest_location_id.user_id:
                _logger.warning(f"Voucher {record.name}: No user_id for dest_location_id {record.dest_location_id.name} (ID: {record.dest_location_id.id})")
                continue
            current_user_id = self.env.uid
            dest_user_id = record.dest_location_id.user_id.id
            record.is_receiver = (dest_user_id == current_user_id)
            _logger.info(f"Voucher {record.name}: is_receiver={record.is_receiver}, dest_user_id={dest_user_id}, current_user_id={current_user_id}, dest_employee={record.dest_location_id.name}")

    def action_dept_approve(self):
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
            store_heads = self.env.ref("store.group_store_head").users
            title = "Transfer Approved by Director"
            message = f"Transfer from {record.source_location_id.name} has been approved by Director and is pending your approval."
            for user in store_heads:
                if user:
                    record.send_notification(message, user, title, record._name, record.id)
                    user.notify_success(title=title, message=message)

    def action_dept_refuse(self):
        for record in self:
            if not record.manager_id or not record.manager_id.user_id:
                raise UserError(_("No manager assigned to the source employee's department."))
            if self.env.user != record.manager_id.user_id:
                raise UserError(_("You are not the manager for this employee's department."))
            if record.state_by_director != 'submitted':
                raise UserError(_("Director can only approve from Submitted state"))
            record.write({
                'state_by_director': 'refused',
                'state': 'refused',
                'director': self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1),
                'director_approved_date': fields.Datetime.now()
            })
            title = "Transfer Refused by Director"
            message = f"Transfer request from {record.source_location_id.name} refused by Director"
            record.send_notification(message, record.checked_by, title, record._name, record.id)
            return {
                'type': 'ir.actions.act_window',
                'name': 'Refuse Request',
                'res_model': 'store.to.store.voucher.refusal.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'active_model': record._name,
                    'active_id': record.id,
                    'is_director': True,
                    'is_store_head': False,
                },
            }

    def action_approve_store_head(self):
        for record in self:
            if record.state_by_store_head != 'submitted':
                raise UserError(_("Store Head can only approve from Submitted state"))
            if not self.env.user.has_group("store.group_store_head"):
                raise UserError(_("Only Store Head can approve."))
            if record.state_by_director != 'approved':
                raise UserError(_("Store Head can only approve after Director approval"))
            if not record.line_ids:
                raise ValidationError(_('Cannot approve transfer without any items'))
            record._transfer_stock()
            record.write({
                'state_by_receiver': 'submitted',
                'state_by_store_head': 'approved',
                'state': 'approved',
                'store_head': self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1),
                'store_head_approved_date': fields.Datetime.now()
            })
            title = "Transfer Approved"
            message = f"Transfer from {record.source_location_id.name} to {record.dest_location_id.name} completed"
            record.send_notification(message, record.checked_by, title, record._name, record.id)
            self.env.user.notify_success(title=title, message=message)
            dest_user = record.dest_location_id.user_id
            if dest_user:
                dest_title = "Transfer Approved, Pending Receipt"
                dest_message = f"A transfer from {record.source_location_id.name} to you has been approved. Please confirm receipt."
                record.send_notification(dest_message, dest_user, dest_title, record._name, record.id)
                dest_user.notify_success(title=dest_title, message=dest_message)
            else:
                _logger.warning(f"No user_id for dest_location_id {record.dest_location_id.name} on voucher {record.name}. Notification not sent.")

    def action_store_refused(self):
        for record in self:
            if not self.env.user.has_group("store.group_store_head"):
                raise UserError(_("Only Store Head can refuse."))
            if record.state_by_store_head != 'submitted':
                raise UserError(_("Store Head can only refuse from Submitted state"))
            record.write({
                'state_by_store_head': 'refused',
                'state': 'refused',
                'store_head': self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1),
            })
            title = "Transfer Refused by Store Head"
            message = f"Transfer request from {record.source_location_id.name} to {record.dest_location_id.name} refused"
            record.send_notification(message, record.checked_by, title, record._name, record.id)
            return {
                'type': 'ir.actions.act_window',
                'name': 'Refuse Request',
                'res_model': 'store.to.store.voucher.refusal.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'active_model': record._name,
                    'active_id': record.id,
                    'is_director': False,
                    'is_store_head': True,
                },
            }

    def action_submit(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_("The transfer request can only be submitted from Draft state."))
            if not record.manager_id or not record.manager_id.user_id:
                raise UserError(_("Your department doesn't have a manager. Please contact the administrator."))
            record.write({
                'state_by_director': 'submitted',
                'state': 'pending',
                'state_by_store_head': 'draft',
            })
            manager_user = record.manager_id.user_id
            title = "Transfer Requested"
            message = f"A transfer request from {record.source_location_id.name} has been submitted."
            record.send_notification(message, manager_user, title, record._name, record.id)
            manager_user.notify_success(title=title, message=message)
            record.env.user.notify_success("Transfer request submitted successfully.")

    def action_receive(self):
        for record in self:
            if record.state != 'approved':
                raise UserError(_("Can only receive a transfer in Approved state"))
            if not record.is_receiver:
                raise UserError(_("Only the destination employee can confirm receipt"))
            record.write({
                'state_by_receiver': 'received',
                'state': 'received'
            })
            title = "Transfer Received"
            message = f"Transfer {record.name} from {record.source_location_id.name} to {record.dest_location_id.name} has been received."
            record.send_notification(message, record.checked_by, title, record._name, record.id)
            self.env.user.notify_success(title=title, message=message)

    def reset_to_draft(self):
        for record in self:
            if self.env.user != record.create_uid:
                raise UserError(_("Only the creator can reset to draft."))
            record.write({
                'state_by_director': 'draft',
                'state_by_store_head': 'draft',
                'state_by_receiver': 'draft',
                'state': 'draft',
                'director': False,
                'store_head': False,
                'director_approved_date': False,
                'store_head_approved_date': False,
            })

    @api.depends('transfer_date')
    def _compute_transfer_date_formatted(self):
        eat_tz = pytz.timezone('Africa/Nairobi')
        for record in self:
            if record.transfer_date:
                utc_dt = pytz.utc.localize(record.transfer_date) if not record.transfer_date.tzinfo else record.transfer_date
                eat_dt = utc_dt.astimezone(eat_tz)
                record.transfer_date_formatted = eat_dt.strftime("%B %-d, %Y %-I%p")
            else:
                record.transfer_date_formatted = "N/A"

    def _get_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)

    @api.depends('create_uid')
    def _check_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid.id == self.env.user.id

    @api.depends_context('uid')
    def _compute_is_store_head(self):
        for record in self:
            record.is_store_head = self.env.user.has_group("store.group_store_head")

    @api.depends_context('uid')
    def _compute_is_director(self):
        for record in self:
            record.is_director = self.env.user.has_group("store.group_director")

    @api.constrains('source_location_id', 'dest_location_id')
    def _check_locations(self):
        for record in self:
            if record.source_location_id == record.dest_location_id:
                raise ValidationError(_('Source and Destination locations must be different.'))

    def _compute_refusal_reason_director_is_visible(self):
        for record in self:
            record.refusal_reason_director_is_visible = bool(record.refusal_reason_director)

    def _compute_refusal_reason_store_head_is_visible(self):
        for record in self:
            record.refusal_reason_store_head_is_visible = bool(record.refusal_reason_store_head)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'OSPM') == 'OSPM':
                vals['name'] = self.env['ir.sequence'].next_by_code('store.to.store.voucher') or 'OSPM'
        records = super(StoreToStoreVoucher, self).create(vals_list)
        for record in records:
            director_users = self.env.ref("group_director").users
            title = "Transfer Requested"
            message = f"A transfer request from {record.source_location_id.name} has been created."
            for user in director_users:
                if user:
                    record.send_notification(message, user, title, record._name, record.id)
                    user.notify_success(title=title, message=message)
            
            employee = self.env['hr.employee'].search([('user_id', '=', record.create_uid.id)], limit=1)
            if employee and employee.parent_id:
                manager = employee.parent_id.user_id
                if manager:
                    manager_title = "New Transfer Request Submitted"
                    manager_message = f"A transfer request ({record.name}) has been created by {employee.name}."
                    record.send_notification(manager_message, manager, manager_title, record._name, record.id)
                    manager.notify_success(title=manager_title, message=manager_message)
        return records

    def _transfer_stock(self):
        for record in self:
            for line in record.line_ids:
                if not line.product_id or line.quantity <= 0:
                    raise ValidationError(_('Invalid product or quantity in transfer lines'))
            source_card = self.env['user.card'].search([('employee_id', '=', record.source_location_id.id)], limit=1)
            if not source_card:
                raise ValidationError(_('Source employee %s has no user card') % record.source_location_id.name)
            dest_card = self.env['user.card'].search([('employee_id', '=', record.dest_location_id.id)], limit=1)
            if not dest_card:
                dest_card = self.env['user.card'].create({
                    'employee_id': record.dest_location_id.id,
                    'name': self.env['ir.sequence'].next_by_code('user.card') or 'New'
                })
            for line in record.line_ids:
                source_line = source_card.property_ids.filtered(lambda l: l.product_id == line.product_id)
                if not source_line or source_line.quantity < line.quantity:
                    raise ValidationError(_('Insufficient quantity for %s') % line.product_id.name)
                source_line.quantity -= line.quantity
                if source_line.quantity <= 0:
                    source_line.unlink()
                dest_line = dest_card.property_ids.filtered(lambda l: l.product_id == line.product_id)
                if dest_line:
                    dest_line.quantity += line.quantity
                else:
                    self.env['user.card.product.line'].create({
                        'card_id': dest_card.id,
                        'product_id': line.product_id.id,
                        'quantity': line.quantity,
                        'uom_id': line.product_uom_id.id or line.product_id.uom_id.id,
                        'status': 'onhand'
                    })

    @api.onchange('source_location_id')
    def _onchange_source_location(self):
        if self.source_location_id:
            self.line_ids = False

class StoreToStoreVoucherLine(models.Model):
    _name = 'store.to.store.voucher.line'
    _description = 'Store to Store Voucher Line'

    voucher_id = fields.Many2one('store.to.store.voucher', string='Voucher', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Product', required=True, domain="[('id', 'in', voucher_id.available_product_ids)]")
    quantity = fields.Float(string='Quantity', required=True)
    product_uom_id = fields.Many2one('uom.uom', string='UOM')
    available_quantity = fields.Float(compute='_compute_available_quantity', readonly=True)
    item_no = fields.Char(string="Item No.")
    parent_combined_state = fields.Selection(related='voucher_id.state', string='Parent Combined State', readonly=True)

    @api.depends('product_id', 'voucher_id.source_location_id')
    def _compute_available_quantity(self):
        for line in self:
            if line.product_id and line.voucher_id.source_location_id:
                user_card = self.env['user.card'].search([('employee_id', '=', line.voucher_id.source_location_id.id)], limit=1)
                line.available_quantity = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id).quantity if user_card else 0
            else:
                line.available_quantity = 0

    @api.constrains('quantity')
    def _check_quantity(self):
        for line in self:
            if line.quantity <= 0:
                raise ValidationError(_('Quantity must be greater than zero for product %s.') % line.product_id.name)
            if line.quantity > line.available_quantity:
                raise ValidationError(_('Transferred quantity (%s) exceeds available quantity (%s) for %s.') % 
                                   (line.quantity, line.available_quantity, line.product_id.name))