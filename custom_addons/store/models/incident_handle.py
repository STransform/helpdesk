from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging
from datetime import timedelta

_logger = logging.getLogger(__name__)

class IncidentHandle(models.Model):
    _name = 'incident.handle'
    _description = 'Incident Handle'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'

    @api.model
    def _valid_field_parameter(self, field, name):
        return name == 'states' or super()._valid_field_parameter(field, name)

    name = fields.Char(string='Reference', required=True, readonly=True)
    incident_id = fields.Many2one('incident', string='Reference Incident', required=True, readonly=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', readonly=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', readonly=True)
    incident_handle_line_ids = fields.One2many('incident.line.handle', 'incident_handle_id', string='Incident Lines', required=True, readonly=True)
    reason = fields.Text(string='Source', required=True, readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('processing', 'Processing'),
        ('in_progress', 'In Progress'),
        ('approved', 'Approved'),
        ('cancelled', 'Cancelled'),
    ], string='Status', readonly=True, copy=False, index=True, default='draft', tracking=True)
    category = fields.Selection([
        ('fixed', 'Fixed'),
        ('nonfixed', 'Non-Fixed'),
    ], string='Category', default="fixed", required=True, readonly=True)
    handling_method = fields.Selection([
        ('replace', 'Replace'),
        ('payment', 'Payment'),
        ('deduct_from_salary', 'Deduct From Salary'),
        ('no_action', 'No Action'),
    ], string='Handling Method', required=True, readonly=True, states={'draft': [('readonly', False)]}, tracking=True)
    replace_option = fields.Selection([
        ('buy_by_self', 'Buy by Self'),
        ('buy_from_company', 'Buy from Company'),
    ], string='Replace Option', states={'in_progress': [('readonly', False)]}, tracking=True)
    attachment_ids = fields.One2many(
        'ir.attachment', 'res_id',
        string='Proof of Payment',
        domain=[('res_model', '=', 'incident.handle'), ('res_field', '=', False)],
        help="Attachments for proof of payment or other documents."
    )
    payment_amount = fields.Monetary(string='Payment Amount', currency_field='currency_id', help="Enter the amount paid as per the proof of payment.", tracking=True)
    total_amount = fields.Monetary(
        string='Total Amount Owed',
        currency_field='currency_id',
        # compute='_compute_total_amount',
        # store=True,
        help="Total amount owed based on incident."
    )
    incident_count = fields.Integer(
        string='Incident Incidents',
        compute='_compute_incident_count',
        help="Number of incident incidents for this employee."
    )
    last_reminder_date = fields.Date(string='Last Reminder Date', readonly=True)
    tolerate_reason = fields.Text(string='Tolerate Reason', readonly=True, states={'in_progress': [('readonly', False)]})
    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id, readonly=True)
    is_creator = fields.Boolean(
        string='Is Creator',
        compute='_compute_is_creator',
        help="True if the current user is the employee who lost the item."
    )

    cancellation_reason = fields.Text(string='Cancellation Reason', readonly=True)

    @api.depends('lost_item_handle_line_ids.total_price')
    def _compute_total_amount(self):
        for record in self:
            record.total_amount = sum(line.total_price for line in record.lost_item_handle_line_ids)

    @api.depends('employee_id.user_id')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = self.env.uid == record.employee_id.user_id.id if record.employee_id.user_id else False
    
    def _compute_incident_count(self):
        for record in self:
            if record.employee_id:
                count = self.env['incident'].search_count([
                    ('employee_id', '=', record.employee_id.id),
                    ('state', 'in', ['dept_approved', 'dceo_approved'])
                ])
                record.incident_count = count
            else:
                record.incident_count = 0

    @api.constrains('attachment_ids')
    def _check_attachment_type(self):
        allowed_mimetypes = ['application/pdf', 'image/jpeg', 'image/png']
        for record in self:
            for attachment in record.attachment_ids:
                if attachment.mimetype not in allowed_mimetypes:
                    raise ValidationError(_("Only PDF, JPEG, or PNG files are allowed as attachments."))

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

    def action_choose_method(self):
        for record in self:
            if not record.handling_method:
                raise ValidationError(_("Please select a handling method before proceeding."))
            if record.state != 'draft':
                raise ValidationError(_("Method can only be chosen in Draft state."))
            record.state = 'processing'
            title = f"Incident Handling Method Chosen: {record.handling_method.capitalize()}"
            message = f"The handling method for {record.name} has been set to {record.handling_method.capitalize()}. Please proceed with processing."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)
        self.env.user.notify_success(
            title=_("Method Selected"),
            message=_("The handling method has been confirmed."),
        )

    def action_process_handling(self):
        for record in self:
            if record.state != 'processing':
                raise ValidationError(_("This action is only available in Processing state."))
            if record.handling_method == 'payment':
                proof_attachments = record.attachment_ids.filtered(
                    lambda att: att.res_model == 'incident.handle' and att.res_id == record.id
                )
                if not proof_attachments:
                    raise ValidationError(_("Please upload a proof of payment document."))
                if not record.payment_amount:
                    raise ValidationError(_("Please enter the payment amount."))
            elif record.handling_method == 'replace':
                if not record.replace_option:
                    raise ValidationError(_("Please select a replace option."))
                if record.replace_option == 'buy_by_self':
                    # Employee presents the product physically - no digital validation needed
                    # Store manager will inspect and approve
                    pass
                elif record.replace_option == 'buy_from_company':
                    # Temporarily disabled - not yet applicable
                    raise ValidationError(_("Buy from Company is not yet available. Please select 'Buy by Self' instead."))
            elif record.handling_method == 'deduct_from_salary':
                # Similar to payment, require proof
                proof_attachments = record.attachment_ids.filtered(
                    lambda att: att.res_model == 'incident.handle' and att.res_id == record.id
                )
                if not proof_attachments:
                    raise ValidationError(_("Please upload a proof of deduction document."))
                if not record.payment_amount:
                    raise ValidationError(_("Please enter the deduction amount."))
            elif record.handling_method == 'no_action':
                if not record.tolerate_reason:
                    raise ValidationError(_("Please provide a reason for no action."))
                # Only reduce from user card, do not update stock
            # For payment, deduct_from_salary, no_action, reduce from user card
            card_reduction_methods = ['payment', 'deduct_from_salary', 'no_action']
            if record.handling_method in card_reduction_methods:
                for line in record.incident_handle_line_ids:
                    user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                    if user_card:
                        if line.is_serialized:
                            # For serialized products, remove the specific serial number
                            product_line = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id and p.lot_id == line.serial_no)
                            if product_line:
                                product_line.unlink()
                        else:
                            # For non-serialized products, deduct quantity
                            product_line = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id)
                            if product_line:
                                new_quantity = product_line[0].quantity - line.quantity_lost
                                if new_quantity > 0:
                                    product_line[0].quantity = new_quantity
                                else:
                                    product_line[0].unlink()
            title = f"Incident Processing: {record.handling_method.capitalize()}"
            message = f"The incident {record.name} is ready for approval via {record.handling_method.capitalize()}."
            self.send_notification(message, record.manager_id.user_id, title, model=self._name, res_id=self.id)
            record.state = 'in_progress'
        self.env.user.notify_success(
            title=_("Processing Started"),
            message=_("The incident handling has moved to In Progress."),
        )

    def action_approve(self):
        for record in self:
            if not self.env.user.has_group("store.group_stock_keeper"):
                raise ValidationError(_("Only store keepers can approve incident handles."))
            if record.state != 'in_progress':
                raise ValidationError(_("This action is only available in In Progress state."))
            if record.handling_method == 'payment':
                proof_attachments = record.attachment_ids.filtered(
                    lambda att: att.res_model == 'incident.handle' and att.res_id == record.id
                )
                if not proof_attachments:
                    raise ValidationError(_("No proof of payment attachment found."))
            elif record.handling_method == 'replace':
                if record.replace_option == 'buy_by_self':
                    # After physical inspection and approval, deduct from user card
                    for line in record.incident_handle_line_ids:
                        user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                        if user_card:
                            if line.is_serialized:
                                # For serialized products, remove the specific serial number
                                product_line = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id and p.lot_id == line.serial_no)
                                if product_line:
                                    product_line.unlink()
                            else:
                                # For non-serialized products, deduct quantity
                                product_line = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id)
                                if product_line:
                                    new_quantity = product_line[0].quantity - line.quantity_lost
                                    if new_quantity > 0:
                                        product_line[0].quantity = new_quantity
                                    else:
                                        product_line[0].unlink()
                elif record.replace_option == 'buy_from_company':
                    # Temporarily disabled - not yet applicable
                    raise ValidationError(_("Buy from Company is not yet available. Please select 'Buy by Self' instead."))
            elif record.handling_method == 'deduct_from_salary':
                proof_attachments = record.attachment_ids.filtered(
                    lambda att: att.res_model == 'incident.handle' and att.res_id == record.id
                )
                if not proof_attachments:
                    raise ValidationError(_("No proof of deduction attachment found."))
            # elif record.handling_method == 'no_action':
            #     if not record.tolerate_reason:
            #         raise ValidationError(_("Tolerate reason is required for approval."))
            
            # No inventory adjustments needed for current implementation
            
            record.state = 'approved'
            title = f"Incident Approved: {record.handling_method.capitalize()}"
            message = f"The incident {record.name} has been approved via {record.handling_method.capitalize()}."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)
        self.env.user.notify_success(
            title=_("Incident Approved"),
            message=_("The incident handling has been approved."),
        )

    def action_cancel(self):
        for record in self:
            if record.state == 'approved':
                raise ValidationError(_("Cannot cancel an approved record."))
        return {
            'type': 'ir.actions.act_window',
            'name': 'Cancellation Reason',
            'res_model': 'incident.refusal.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id, 'active_model': self._name, 'action_type': 'cancel'}
        }

    def action_return_to_processing(self):
        for record in self:
            if not self.env.user.has_group("store.group_stock_keeper"):
                raise ValidationError(_("Only store keepers can return cancelled records to processing."))
            if record.state != 'cancelled':
                raise ValidationError(_("This action is only available for cancelled records."))
            record.state = 'processing'
            title = "Incident Returned to Processing"
            message = f"The incident {record.name} has been returned to processing. Please complete the handling."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)
        self.env.user.notify_info(
            title=_("Returned to Processing"),
            message=_("The incident handling is back in Processing."),
        )

    @api.model
    def _cron_send_payment_reminders(self):
        unpaid_records = self.search([
            ('handling_method', '=', 'payment'),
            ('state', 'in', ['draft', 'processing', 'in_progress']),
            '|', ('last_reminder_date', '=', False),
                 ('last_reminder_date', '<', fields.Date.today() - timedelta(days=7))
        ])
        for record in unpaid_records:
            title = "Reminder: Handle Incident"
            message = f"Please handle the incident {record.name} within 7 days by choosing a method or uploading proof if applicable."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=record.id)
            record.last_reminder_date = fields.Date.today()

    def write(self, vals):
        for record in self:
            if record.state == 'approved':
                raise ValidationError(_("You cannot edit an incident handle record that is already approved."))
        return super(IncidentHandle, self).write(vals)

class IncidentLineHandle(models.Model):
    _name = 'incident.line.handle'
    _description = 'Incident Line'

    incident_handle_id = fields.Many2one(
        'incident.handle',
        string='Incident Handle Reference',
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
    quantity_lost = fields.Float(string='Quantity Lost', default=1.0, required=True)
    total_price = fields.Float(
        string='Total Price',
        compute='_compute_total_price',
        store=True
    )
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measurement')
    serial_no = fields.Many2one('stock.lot', string='Serial No', domain="[('product_id', '=', product_id)]")
    is_serialized = fields.Boolean(string='Is Serialized', compute='_compute_is_serialized', store=False)

    @api.depends('quantity_lost', 'price_unit')
    def _compute_total_price(self):
        for rec in self:
            rec.total_price = rec.quantity_lost * rec.price_unit

    @api.depends('product_id')
    def _compute_is_serialized(self):
        for rec in self:
            rec.is_serialized = rec.product_id.tracking == 'serial' if rec.product_id else False

    @api.constrains('product_id', 'quantity_lost', 'serial_no', 'is_serialized')
    def _check_quantity_available(self):
        for rec in self:
            if not rec.product_id or not rec.quantity_lost:
                continue
            if rec.is_serialized:
                if rec.quantity_lost != 1:
                    raise ValidationError("For serialized products, quantity must be 1.")
                if not rec.serial_no:
                    raise ValidationError("Please select a serial number for serialized products.")

    def write(self, vals):
        for record in self:
            if record.incident_handle_id.state in ['approved', 'cancelled']:
                raise ValidationError("You cannot edit an incident handle record that is already approved or cancelled.")
        return super(IncidentLineHandle, self).write(vals)

    def unlink(self):
        for record in self:
            if record.incident_handle_id.state in ['approved', 'cancelled']:
                raise ValidationError("You cannot delete an incident handle record that is already approved or cancelled.")
        return super(IncidentLineHandle, self).unlink()