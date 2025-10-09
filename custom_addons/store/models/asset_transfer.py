from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import formatLang
from datetime import datetime
import pytz
import logging

_logger = logging.getLogger(__name__)

class AssetTransfer(models.Model):
    _name = 'store.asset.transfer'
    _description = 'Fixed Asset Transfer'
    _inherit = ['mail.thread', 'mail.activity.mixin'] 
    _order = 'create_date desc'

    name = fields.Char(string="Transfer Reference", default=lambda self: _('New'), readonly=True, copy=False, help="Reference Number of Store Transfer", tracking=True)    

    # checked_by = fields.Many2one('res.users', string="Transferred By", default=lambda self: self.env.user, readonly=True)
    transfer_date = fields.Datetime(string='Transfer Date', default=fields.Datetime.now, required=True, readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', related='source_employee_id.department_id', store=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', related='source_employee_id.parent_id', store=True)
    source_employee_id = fields.Many2one('hr.employee', string="Transfer From", readonly=True, default=lambda self: self._get_current_employee(), required=True)
    dest_employee_id = fields.Many2one('hr.employee', string="Transfer To", required=True)
    source_card_id = fields.Many2one('user.card', compute='_compute_source_card', store=True, compute_sudo=True)
    dest_card_id = fields.Many2one('user.card', compute='_compute_dest_card', store=True, compute_sudo=True)
    line_ids = fields.One2many('store.asset.transfer.line', 'transfer_id', string='Transfer Lines')
    dept_refusal_reason = fields.Text("Refusal Reason")
    store_refusal_reason = fields.Text("Refusal Reason")
    receiver_refusal_reason = fields.Text("Refusal Reason")
    inspector_id = fields.Many2one('res.users', string='Inspector')

    # refusal_reason_store_head = fields.Text("Refusal Reason")
    # refusal_reason_director = fields.Text("Refusal Reason Director")
    # refusal_reason_director_is_visible = fields.Boolean(compute='_compute_refusal_reason_director_is_visible', store=False)
    # refusal_reason_store_head_is_visible = fields.Boolean(compute='_compute_refusal_reason_store_head_is_visible', store=False)
    # store_head = fields.Many2one('hr.employee', string="Store Head", readonly=True, tracking=True)
    # director = fields.Many2one('hr.employee', string="Director", readonly=True, tracking=True)
    # is_director = fields.Boolean(compute="_compute_is_director", store=False)
    # is_store_head = fields.Boolean(compute="_compute_is_store_head", store=False)
    is_receiver = fields.Boolean(compute="_compute_is_receiver", store=False)
    store_approved_date = fields.Datetime(string="Store Keeper Approved Date", readonly=True, tracking=True)
    dept_approved_date = fields.Datetime(string="Director Approved Date", readonly=True, tracking=True)
    is_creator = fields.Boolean(compute='_check_is_creator', store=False)
    description = fields.Text(string='Description')
    is_manager = fields.Boolean(compute='_compute_is_manager', store=False)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('requested', 'Requested'),
        ('dept_approved', 'Department Approved'),
        ('under_inspection', 'Under Inspection'),
        ('inspections_done', 'Inspections Done'),
        ('dept_refused', 'Department Refused'),
        ('store_approved', 'Store Approved'),
        ('store_refused', 'Store Refused'),
        ('received', 'Received'),
        ('refused', 'Refused')
    ], string='Status', default='draft', readonly=True)

    inspection_count = fields.Integer(
        string="Inspection Count",
        compute="_compute_inspection_count",
        store=False,
    )
    quality_inspection_ids = fields.One2many(
        "store.quality.inspection",
        "asset_transfer_id",
        string="Quality Inspections",
    )
    @api.depends('quality_inspection_ids')
    def _compute_inspection_count(self):
        for record in self:
            record.inspection_count = len(record.quality_inspection_ids)

    def action_store_inspect(self):
        for record in self:
            if record.state != 'dept_approved':
                raise UserError(_("Can only send for inspection from Department Approved state."))
            if not record.inspector_id:
                raise UserError(_("Please assign an inspector before sending for inspection."))
            # Create quality inspections for each transfer line
            inspections = []
            for line in record.line_ids:
                inspection = self.env['store.quality.inspection'].create({
                    'product_id': line.product_id.id,
                    'asset_transfer_id': record.id,
                    'employee_id': record.source_employee_id.id,
                    'inspector_id': record.inspector_id.id,
                })
                inspections.append(inspection.id)
            record.write({'state': 'under_inspection'})
            # Optionally notify inspector(s)
            self.env.user.notify_success(
                title=_("Inspection Triggered"),
                message=_("Quality inspections have been created."),
            )
            
            # Notify inspector
            title = "Asset Transfer Assigned for Inspection"
            message = f"You have been assigned to inspect the asset transfer from {record.source_employee_id.name}."
            record.send_notification(message, record.inspector_id, title, record._name, record.id)

    def _check_inspections_done(self):
        for record in self:
            if record.state == 'under_inspection':
                all_done = all(i.state == 'submitted' for i in record.quality_inspection_ids)
                if all_done and record.quality_inspection_ids:
                    record.write({'state': 'inspections_done'})

    def action_open_inspection_for_user(self):
        """
        Open the quality inspection form for the current user (inspector)
        for this asset transfer. If multiple inspections exist, prefer a
        pending one (state != 'submitted'). If none exist for the user,
        fall back to the list filtered by this transfer.
        """
        self.ensure_one()
        Inspection = self.env['store.quality.inspection']

        domain = [('asset_transfer_id', '=', self.id)]
        # Prefer inspections assigned to the current user
        assigned_domain = domain + [('inspector_id', '=', self.env.user.id)]
        inspections = Inspection.search(assigned_domain, order='create_date asc')
        pending = inspections.filtered(lambda i: i.state != 'submitted')

        inspection_to_open = (pending[:1] or inspections[:1])
        if inspection_to_open:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'store.quality.inspection',
                'view_mode': 'form',
                'res_id': inspection_to_open.id,
                'target': 'current',
                'context': {
                    'default_asset_transfer_id': self.id,
                }
            }

        # Fallback: open the action list filtered by this transfer
        action = self.env.ref('store.action_store_quality_inspection').read()[0]
        action['domain'] = domain
        ctx = action.get('context') or {}
        # ensure context is a dict (read may return a string repr)
        if isinstance(ctx, str):
            try:
                # Odoo stores contexts as strings in some cases: "{'key': value}"
                ctx = eval(ctx)
            except Exception:
                ctx = {}
        ctx.update({'search_default_asset_transfer_id': self.id})
        action['context'] = ctx
        return action

    
    
    
    # state_by_director = fields.Selection([
    #     ('draft', "Draft"),
    #     ('submitted', 'Submitted'),
    #     ('approved', 'Approved'),
    #     ('refused', 'Refused'),
    # ], default='draft', string="Director", tracking=True)
    # state_by_store_head = fields.Selection([
    #     ('draft', "Draft"),
    #     ('submitted', 'Submitted'),
    #     ('approved', 'Approved'),
    #     ('refused', 'Refused'),
    # ], default='draft', string="Store Head", tracking=True)
    # state_by_receiver = fields.Selection([
    #     ('draft', "Draft"),
    #     ('submitted', 'Submitted'),
    #     ('pending', 'Pending'),
    #     ('received', 'Received'),
    # ], default='pending', string="Receiver", tracking=True)
    
    
    
    transfer_date_formatted = fields.Char(compute="_compute_transfer_date_formatted", string="Date", store=True, tracking=True)
    available_product_ids = fields.Many2many('product.product', compute='_compute_available_products', string='Available Products', compute_sudo=True)

    @api.depends('source_employee_id')
    def _compute_source_card(self):
        for record in self:
            if record.source_employee_id:
                record.source_card_id = self.env['user.card'].sudo().search([('employee_id', '=', record.source_employee_id.id)], limit=1)
            else:
                record.source_card_id = False

    @api.depends('dest_employee_id')
    def _compute_dest_card(self):
        for record in self:
            if record.dest_employee_id:
                record.dest_card_id = self.env['user.card'].sudo().search([('employee_id', '=', record.dest_employee_id.id)], limit=1)
            else:
                record.dest_card_id = False

    @api.depends('source_employee_id')
    def _compute_available_products(self):
        for voucher in self:
            if voucher.source_employee_id:
                card = self.env['user.card'].sudo().search([('employee_id', '=', voucher.source_employee_id.id)], limit=1)
                voucher.available_product_ids = card.property_ids.mapped('product_id') if card else False
            else:
                voucher.available_product_ids = False

    @api.model
    def send_notification(self, message, user, title, model, res_id):
        if user:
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

    # @api.depends('state_by_store_head', 'state_by_director', 'state_by_receiver')
    # def _compute_combined_state(self):
    #     for record in self:
    #         if 'refused' in [record.state_by_store_head, record.state_by_director]:
    #             record.state = 'refused'
    #         elif record.state_by_director == 'draft' and record.state_by_store_head == 'draft':
    #             record.state = 'draft'
    #         elif record.state_by_director == 'approved' and record.state_by_store_head == 'approved':
    #             if record.state_by_receiver == 'received':
    #                 record.state = 'received'
    #             else:
    #                 record.state = 'approved'
    #         else:
    #             record.state = 'pending'


    @api.depends('dest_employee_id')
    def _compute_is_receiver(self):
        for record in self:
            record.is_receiver = False
            if not record.dest_employee_id:
                _logger.warning(f"Voucher {record.name}: No dest_employee_id set")
                continue
            if not record.dest_employee_id.user_id:
                _logger.warning(f"Voucher {record.name}: No user_id for dest_employee_id {record.dest_employee_id.name} (ID: {record.dest_employee_id.id})")
                continue
            current_user_id = self.env.uid
            dest_user_id = record.dest_employee_id.user_id.id
            record.is_receiver = (dest_user_id == current_user_id)
            _logger.info(f"Voucher {record.name}: is_receiver={record.is_receiver}, dest_user_id={dest_user_id}, current_user_id={current_user_id}, dest_employee={record.dest_employee_id.name}")

    @api.constrains('line_ids')
    def _check_lines_exist(self):
        for record in self:
            if not record.line_ids:
                raise ValidationError(_('Asset transfer must have at least one item.'))

    def action_dept_approve(self):
        for record in self:
            if not record.manager_id or not record.manager_id.user_id:
                raise UserError(_("No manager assigned to the source employee's department."))
            if self.env.user != record.manager_id.user_id:
                raise UserError(_("You are not the manager for this employee's department."))
            if record.state != 'requested':
                raise UserError(_("Director can only approve from Requested state"))
            record.write({
                'state': 'dept_approved',
                'dept_approved_date': fields.Datetime.now()
            })
            store_keepers = self.env.ref("store.group_stock_keeper").users
            title = "Transfer Approved by Director"
            message = f"Transfer from {record.source_employee_id.name} has been approved by Director and is pending your approval."
            for user in store_keepers:
                if user:
                    record.send_notification(message, user, title, record._name, record.id)
                    user.notify_success(title=title, message=message)
        self.env.user.notify_success(
            title=_("Department Approval"),
            message=_("The asset transfer has been approved by the department."),
        )

    def action_dept_refuse(self):
        for record in self:
            if not record.manager_id or not record.manager_id.user_id:
                raise UserError(_("No manager assigned to the source employee's department."))
            if self.env.user != record.manager_id.user_id:
                raise UserError(_("You are not the manager for this employee's department."))
            if record.state != 'requested':
                raise UserError(_("Director can only refuse from Requested state"))
            record.write({
                'state': 'dept_refused',
                'dept_approved_date': fields.Datetime.now()
            })
            title = "Transfer Refused by Director"
            message = f"Transfer request from {record.source_employee_id.name} refused by Director"
            record.send_notification(message, record.create_uid, title, record._name, record.id)
        self.env.user.notify_warning(
            title=_("Transfer Refused"),
            message=_("You refused the asset transfer."),
        )
        return {
            'type': 'ir.actions.act_window',
            'name': 'Refuse Request',
            'res_model': 'store.to.store.voucher.refusal.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_model': record._name,
                'active_id': record.id,
            },
        }

    def action_approve_store_head(self):
        for record in self:
            if record.state != 'inspections_done':
                raise UserError(_("Store Head can only approve from Inspections Done state"))
            if not self.env.user.has_group("store.group_stock_keeper"):
                raise UserError(_("Only Store Keeper can approve."))
            if not record.line_ids:
                raise ValidationError(_('Cannot approve transfer without any items'))
            record.write({
                'state': 'store_approved',
                'store_approved_date': fields.Datetime.now()
            })
            title = "Transfer Approved"
            message = f"Transfer from {record.source_employee_id.name} to {record.dest_employee_id.name} completed"
            record.send_notification(message, record.create_uid, title, record._name, record.id)
            self.env.user.notify_success(title=title, message=message)
            dest_user = record.dest_employee_id.user_id
            if dest_user:
                dest_title = "Transfer Approved, Pending Receipt"
                dest_message = f"A transfer from {record.source_employee_id.name} to you has been approved. Please confirm receipt."
                record.send_notification(dest_message, dest_user, dest_title, record._name, record.id)
                dest_user.notify_success(title=dest_title, message=dest_message)

    def action_store_refused(self):
        for record in self:
            if not self.env.user.has_group("store.group_stock_keeper"):
                raise UserError(_("Only Store Keeper can refuse."))
            if record.state != 'inspections_done':
                raise UserError(_("Store Head can only refuse from Inspections Done state"))
            record.write({
                'state': 'store_refused',
            })
            title = "Transfer Refused by Store Keeper"
            message = f"Transfer request from {record.source_employee_id.name} to {record.dest_employee_id.name} refused"
            record.send_notification(message, record.create_uid, title, record._name, record.id)
        self.env.user.notify_warning(
            title=_("Transfer Refused"),
            message=_("You refused the asset transfer as Store Keeper."),
        )
        return {
            'type': 'ir.actions.act_window',
            'name': 'Refuse Request',
            'res_model': 'store.to.store.voucher.refusal.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_model': record._name,
                'active_id': record.id,
            },
        }

    def action_submit(self):
        for record in self:
            if record.state != 'draft':
                raise UserError(_("The transfer request can only be submitted from Draft state."))
            if not record.manager_id or not record.manager_id.user_id:
                raise UserError(_("Your department doesn't have a manager. Please contact the administrator."))
            record.write({
                'state': 'requested',
            })
            manager_user = record.manager_id.user_id
            title = "Transfer Requested"
            message = f"A transfer request from {record.source_employee_id.name} has been submitted."
            record.send_notification(message, manager_user, title, record._name, record.id)
            manager_user.notify_success(title=title, message=message)
            record.env.user.notify_success(
                title=_("Transfer Submitted"),
                message=_("The transfer request has been submitted."),
            )

    def action_select_serials_wizard(self):
        return {
            'name': 'Select Serial Numbers',
            'type': 'ir.actions.act_window',
            'res_model': 'store.asset.transfer.serial.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id},
        }

    def action_receive(self):
        for record in self:
            if any(line.quantity > 1 and line.is_serialized for line in record.line_ids):
                return record.action_select_serials_wizard()
            if record.state != 'store_approved':
                raise UserError(_("Can only receive a transfer in Store Approved state"))
            if not record.is_receiver:
                raise UserError(_("Only the destination employee can confirm receipt"))
            
            # Transfer stock from sender's card to receiver's card
            record._transfer_stock()
            
            record.write({
                'state': 'received'
            })
            title = "Transfer Received"
            message = f"Transfer {record.name} from {record.source_employee_id.name} to {record.dest_employee_id.name} has been received."
            record.send_notification(message, record.create_uid, title, record._name, record.id)
            self.env.user.notify_success(title=title, message=message)


    def reset_to_draft(self):
        for record in self:
            if self.env.user != record.create_uid:
                raise UserError(_("Only the creator can reset to draft."))
            record.write({
                'state': 'draft',
                'dept_approved_date': False,
                'store_approved_date': False,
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

    def _get_current_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)

    @api.depends('create_uid')
    def _check_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid.id == self.env.user.id

    # @api.depends_context('uid')
    # def _compute_is_store_head(self):
    #     for record in self:
    #         record.is_store_head = self.env.user.has_group("store.group_store_head")

    # @api.depends_context('uid')
    # def _compute_is_director(self):
    #     for record in self:
    #         record.is_director = self.env.user.has_group("store.group_director")

    @api.constrains('source_employee_id', 'dest_employee_id')
    def _check_locations(self):
        for record in self:
            if record.source_employee_id == record.dest_employee_id:
                raise ValidationError(_('Source and Destination employees must be different.'))

    def _compute_refusal_reason_director_is_visible(self):
        for record in self:
            record.refusal_reason_director_is_visible = bool(record.refusal_reason_director)

    def _compute_refusal_reason_store_head_is_visible(self):
        for record in self:
            record.refusal_reason_store_head_is_visible = bool(record.refusal_reason_store_head)
    
    # @api.model_create_multi
    # def create(self, vals_list):
    #     """Automatically generate a reference number for new store requisition."""
    #     for vals in vals_list:
    #         if vals.get('name', _('New')) == _('New'):
    #             vals['name'] = self.env['ir.sequence'].next_by_code('store.requisition') or _('New')
    #     return super(StoreRequisition, self).create(vals_list)


    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # if vals.get('name', 'OTECH') == 'OTECH':
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('store.asset.transfer') or _('New')
        records = super(AssetTransfer, self).create(vals_list)

        for record in records:
            store_keeper_users = self.env.ref("store.group_stock_keeper").users
            title = "Transfer Requested"
            message = f"A transfer request from {record.source_employee_id.name} has been created."
            for user in store_keeper_users:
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
            # Re-fetch cards with sudo to bypass user.card visibility restrictions
            source_card = self.env['user.card'].sudo().search([('employee_id', '=', record.source_employee_id.id)], limit=1)
            if not source_card:
                raise ValidationError(_('Source user card not found'))
            
            # Get or create destination card
            dest_card = self.env['user.card'].sudo().search([('employee_id', '=', record.dest_employee_id.id)], limit=1)
            created_new = False
            if not dest_card:
                # Build line vals for the new card
                line_vals = []
                for line in record.line_ids:
                    if line.is_serialized and line.serial_no:
                        vals = {
                            'product_id': line.product_id.id,
                            'quantity': 1.0,
                            'uom_id': line.serial_no.sudo().uom_id.id,
                            'serial_no': line.serial_no.sudo().serial_no,
                            'status': 'onhand'
                        }
                        line_vals.append(vals)
                    else:
                        vals = {
                            'product_id': line.product_id.id,
                            'quantity': line.quantity,
                            'uom_id': line.product_uom_id.id or line.product_id.uom_id.id,
                            'serial_no': False,
                            'status': 'onhand'
                        }
                        line_vals.append(vals)
                dest_card = self.env['user.card'].sudo().create({
                    'employee_id': record.dest_employee_id.id,
                    'property_ids': [(0, 0, vals) for vals in line_vals]
                })
                created_new = True
                _logger.info(f"Created new user card {dest_card.name} for employee {record.dest_employee_id.name}")
                # Invalidate the computed field cache so it gets updated
                record.invalidate_recordset(['dest_card_id'])
            
            for line in record.line_ids:
                if line.is_serialized and line.serial_no:
                    # For existing dest_card, add the line
                    if not created_new:
                        self.env['user.card.product.line'].sudo().create({
                            'card_id': dest_card.id,
                            'product_id': line.product_id.id,
                            'quantity': 1.0,
                            'uom_id': line.serial_no.sudo().uom_id.id,
                            'serial_no': line.serial_no.sudo().serial_no,
                            'status': 'onhand'
                        })
                    
                    # Remove the serial line from source card
                    line.serial_no.sudo().unlink()
                    
                else:
                    # For existing dest_card, add to destination
                    if not created_new:
                        dest_lines = self.env['user.card.product.line'].sudo().search([
                            ('card_id', '=', dest_card.id),
                            ('product_id', '=', line.product_id.id),
                            ('serial_no', '=', False),
                        ], limit=1)
                        if dest_lines:
                            dest_lines.quantity += line.quantity
                        else:
                            self.env['user.card.product.line'].sudo().create({
                                'card_id': dest_card.id,
                                'product_id': line.product_id.id,
                                'quantity': line.quantity,
                                'uom_id': line.product_uom_id.id or line.product_id.uom_id.id,
                                'status': 'onhand'
                            })
                    
                    # Deduct from source lines
                    source_lines = self.env['user.card.product.line'].sudo().search([
                        ('card_id', '=', source_card.id),
                        ('product_id', '=', line.product_id.id),
                        ('serial_no', '=', False),
                    ], order='create_date asc')
                    total_available = sum(source_lines.mapped('quantity'))
                    if total_available < line.quantity:
                        raise ValidationError(_('Insufficient quantity for %s') % line.product_id.name)
                    
                    # Deduct from source lines
                    remaining_qty = line.quantity
                    for src_line in source_lines:
                        if remaining_qty <= 0:
                            break
                        deduct_qty = min(src_line.quantity, remaining_qty)
                        src_line.quantity -= deduct_qty
                        remaining_qty -= deduct_qty
                        if src_line.quantity <= 0:
                            src_line.sudo().unlink()

    @api.onchange('source_employee_id')
    def _onchange_source_location(self):
        if self.source_employee_id:
            self.line_ids = False

class AssetTransferLine(models.Model):
    _name = 'store.asset.transfer.line'
    _description = 'Asset Transfer Line'

    transfer_id = fields.Many2one('store.asset.transfer', string='Transfer', required=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Product', required=True, domain="[('id', 'in', transfer_id.available_product_ids)]")
    quantity = fields.Float(string='Quantity', default=1.0, required=True)
    serial_no = fields.Many2one('user.card.product.line', string='Serial No', domain="[('serial_no', '!=', False), ('serial_no', '!=', '')]")
    product_uom_id = fields.Many2one('uom.uom', string='UOM', default=lambda self: self.env.ref('uom.product_uom_unit').id)
    available_quantity = fields.Float(compute='_compute_available_quantity', readonly=True)
    is_serialized = fields.Boolean(string='Is Serialized', compute='_compute_is_serialized', store=False)
    # item_no = fields.Char(string="Item No.")
    # parent_combined_state = fields.Selection(related='transfer_id.state', string='Parent Combined State', readonly=True)

    @api.depends('product_id', 'transfer_id.source_card_id')
    def _compute_available_quantity(self):
        for line in self:
            if line.product_id and line.transfer_id.source_card_id:
                matching_lines = line.transfer_id.source_card_id.property_ids.filtered(lambda p: p.product_id == line.product_id)
                if line.is_serialized:
                    line.available_quantity = len(matching_lines.filtered(lambda p: p.serial_no))
                else:
                    line.available_quantity = sum(matching_lines.filtered(lambda p: not p.serial_no).mapped('quantity'))
            else:
                line.available_quantity = 0

    @api.depends('product_id', 'transfer_id.source_employee_id')
    def _compute_is_serialized(self):
        for line in self:
            if line.transfer_id.source_employee_id and line.product_id:
                user_card = self.env['user.card'].search([('employee_id', '=', line.transfer_id.source_employee_id.id)], limit=1)
                if user_card:
                    product_lines = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id and p.serial_no)
                    line.is_serialized = bool(product_lines)
                else:
                    line.is_serialized = False
            else:
                line.is_serialized = False

    def _get_serial_domain(self):
        if self.transfer_id and self.transfer_id.source_employee_id and self.product_id:
            domain = [
                ('card_id.employee_id', '=', self.transfer_id.source_employee_id.id),
                ('product_id', '=', self.product_id.id),
                ('serial_no', '!=', False),
                ('serial_no', '!=', '')
            ]
            return domain
        return [('id', '=', False)]

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id and self.transfer_id and self.transfer_id.source_employee_id:
            user_card = self.env['user.card'].search([('employee_id', '=', self.transfer_id.source_employee_id.id)], limit=1)
            if user_card:
                product_lines = user_card.property_ids.filtered(lambda p: p.product_id == self.product_id and p.serial_no)
                if product_lines:
                    self.quantity = 1.0
                    self.serial_no = False  # Reset to let user choose

    @api.constrains('quantity', 'product_id', 'serial_no', 'is_serialized')
    def _check_quantity(self):
        for line in self:
            if line.quantity <= 0:
                raise ValidationError(_('Quantity must be greater than zero for product %s.') % line.product_id.name)
            
            if line.is_serialized:
                if line.quantity == 1.0 and not line.serial_no:
                    raise ValidationError(_('Serial number is required for serialized product %s.') % line.product_id.name)
                if line.quantity > 1.0 and line.serial_no:
                    raise ValidationError(_('Cannot set serial number when quantity >1 for serialized product %s.') % line.product_id.name)
                if line.quantity > 1.0 and line.quantity != int(line.quantity):
                    raise ValidationError(_('Quantity must be integer for serialized product %s.') % line.product_id.name)
            else:
                if line.quantity > line.available_quantity:
                    raise ValidationError(_('Transferred quantity (%s) exceeds available quantity (%s) for %s.') % 
                                       (line.quantity, line.available_quantity, line.product_id.name))

    @api.constrains('product_id', 'serial_no')
    def _check_unique_serial(self):
        for line in self:
            if line.serial_no:
                duplicate = self.search([
                    ('transfer_id', '=', line.transfer_id.id),
                    ('product_id', '=', line.product_id.id),
                    ('serial_no', '=', line.serial_no.id),
                    ('id', '!=', line.id)
                ])
                if duplicate:
                    raise ValidationError(_('Serial number %s is already used for product %s in this transfer.') % (line.serial_no.serial_no, line.product_id.name))
