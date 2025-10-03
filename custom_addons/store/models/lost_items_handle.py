from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging
from datetime import timedelta

_logger = logging.getLogger(__name__)

class LostItemsHandle(models.Model):
    _name = 'lost.items.handle'
    _description = 'Lost Items Handle'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'

    name = fields.Char(string='Reference', required=True, readonly=True)
    lost_item_id = fields.Many2one('lost.items', string='Reference Lost Items', required=True, readonly=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', readonly=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', readonly=True)
    lost_item_handle_line_ids = fields.One2many('lost.items.line.handle', 'lost_item_handle_id', string='Lost Items Lines', required=True, readonly=True)
    reason = fields.Text(string='Source', required=True, readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('processing', 'Processing'),
        ('in_progress', 'In Progress'),
        ('approved', 'Approved'),
        ('cancelled', 'Cancelled'),
    ], string='Status', readonly=True, copy=False, index=True, default='draft')
    category = fields.Selection([
        ('fixed', 'Fixed'),
        ('nonfixed', 'Non-Fixed'),
    ], string='Category', default="fixed", required=True, readonly=True)
    handling_method = fields.Selection([
        ('replace', 'Replace'),
        ('payment', 'Payment'),
        ('deduct_from_salary', 'Deduct From Salary'),
        ('no_action', 'No Action'),
    ], string='Handling Method', required=True, readonly=True, states={'draft': [('readonly', False)]})
    replace_option = fields.Selection([
        ('buy_by_self', 'Buy by Self'),
        ('buy_from_company', 'Buy from Company'),
    ], string='Replace Option', states={'in_progress': [('readonly', False)]})
    attachment_ids = fields.One2many(
        'ir.attachment', 'res_id',
        string='Proof of Payment',
        domain=[('res_model', '=', 'lost.items.handle'), ('res_field', '=', False)],
        help="Attachments for proof of payment or other documents."
    )
    payment_amount = fields.Monetary(string='Payment Amount', currency_field='currency_id', help="Enter the amount paid as per the proof of payment.")
    total_amount = fields.Monetary(
        string='Total Amount Owed',
        currency_field='currency_id',
        # compute='_compute_total_amount',
        # store=True,
        help="Total amount owed based on lost items."
    )
    lost_item_count = fields.Integer(
        string='Lost Item Incidents',
        compute='_compute_lost_item_count',
        help="Number of lost item incidents for this employee."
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
    
    def _compute_lost_item_count(self):
        for record in self:
            if record.employee_id:
                count = self.env['lost.items'].search_count([
                    ('employee_id', '=', record.employee_id.id),
                    ('state', 'in', ['dept_approved', 'dceo_approved'])
                ])
                record.lost_item_count = count
            else:
                record.lost_item_count = 0

    @api.constrains('attachment_ids')
    def _check_attachment_type(self):
        allowed_mimetypes = ['application/pdf', 'image/jpeg', 'image/png']
        for record in self:
            for attachment in record.attachment_ids:
                if attachment.mimetype not in allowed_mimetypes:
                    raise ValidationError(_("Only PDF, JPEG, or PNG files are allowed as attachments."))

    @api.model
    def send_notification(self, message, user, title, model, res_id):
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
            title = f"Lost Item Handling Method Chosen: {record.handling_method.capitalize()}"
            message = f"The handling method for {record.name} has been set to {record.handling_method.capitalize()}. Please proceed with processing."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)

    def action_process_handling(self):
        for record in self:
            if record.state != 'processing':
                raise ValidationError(_("This action is only available in Processing state."))
            if record.handling_method == 'payment':
                proof_attachments = record.attachment_ids.filtered(
                    lambda att: att.res_model == 'lost.items.handle' and att.res_id == record.id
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
                    lambda att: att.res_model == 'lost.items.handle' and att.res_id == record.id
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
                for line in record.lost_item_handle_line_ids:
                    user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                    if user_card:
                        product_line = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id)
                        if product_line:
                            product_line[0].quantity -= line.quantity_lost
                            if product_line[0].quantity <= 0:
                                product_line[0].unlink()
            title = f"Lost Item Processing: {record.handling_method.capitalize()}"
            message = f"The lost item {record.name} is ready for approval via {record.handling_method.capitalize()}."
            self.send_notification(message, record.manager_id.user_id, title, model=self._name, res_id=self.id)
            record.state = 'in_progress'

    def action_approve(self):
        for record in self:
            if not self.env.user.has_group("store.group_stock_keeper"):
                raise ValidationError(_("Only store keepers can approve lost item handles."))
            if record.state != 'in_progress':
                raise ValidationError(_("This action is only available in In Progress state."))
            if record.handling_method == 'payment':
                proof_attachments = record.attachment_ids.filtered(
                    lambda att: att.res_model == 'lost.items.handle' and att.res_id == record.id
                )
                if not proof_attachments:
                    raise ValidationError(_("No proof of payment attachment found."))
            elif record.handling_method == 'replace':
                if record.replace_option == 'buy_by_self':
                    # After physical inspection and approval, deduct from user card
                    for line in record.lost_item_handle_line_ids:
                        user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                        if user_card:
                            product_line = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id)
                            if product_line:
                                product_line[0].quantity -= line.quantity_lost
                                if product_line[0].quantity <= 0:
                                    product_line[0].unlink()
                elif record.replace_option == 'buy_from_company':
                    # Temporarily disabled - not yet applicable
                    raise ValidationError(_("Buy from Company is not yet available. Please select 'Buy by Self' instead."))
            elif record.handling_method == 'deduct_from_salary':
                proof_attachments = record.attachment_ids.filtered(
                    lambda att: att.res_model == 'lost.items.handle' and att.res_id == record.id
                )
                if not proof_attachments:
                    raise ValidationError(_("No proof of deduction attachment found."))
            elif record.handling_method == 'no_action':
                if not record.tolerate_reason:
                    raise ValidationError(_("Tolerate reason is required for approval."))
            
            # No inventory adjustments needed for current implementation
            
            record.state = 'approved'
            title = f"Lost Item Approved: {record.handling_method.capitalize()}"
            message = f"The lost item {record.name} has been approved via {record.handling_method.capitalize()}."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)

    def action_cancel(self):
        for record in self:
            if record.state == 'approved':
                raise ValidationError(_("Cannot cancel an approved record."))
        return {
            'type': 'ir.actions.act_window',
            'name': 'Cancellation Reason',
            'res_model': 'lost.items.refusal.wizard',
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
            title = "Lost Item Returned to Processing"
            message = f"The lost item {record.name} has been returned to processing. Please complete the handling."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)

    @api.model
    def _cron_send_payment_reminders(self):
        unpaid_records = self.search([
            ('handling_method', '=', 'payment'),
            ('state', 'in', ['draft', 'processing', 'in_progress']),
            '|', ('last_reminder_date', '=', False),
                 ('last_reminder_date', '<', fields.Date.today() - timedelta(days=7))
        ])
        for record in unpaid_records:
            title = "Reminder: Handle Lost Item"
            message = f"Please handle the lost item {record.name} within 7 days by choosing a method or uploading proof if applicable."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=record.id)
            record.last_reminder_date = fields.Date.today()

class LostItemsLineHandle(models.Model):
    _name = 'lost.items.line.handle'
    _description = 'Lost Items Line'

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
    quantity_lost = fields.Float(string='Quantity Lost', default=1.0, required=True)
    total_price = fields.Float(
        string='Total Price',
        compute='_compute_total_price',
        store=True
    )
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measurement')

    @api.depends('quantity_lost', 'price_unit')
    def _compute_total_price(self):
        for rec in self:
            rec.total_price = rec.quantity_lost * rec.price_unit

    def write(self, vals):
        for record in self:
            if record.state in ['approved', 'cancelled']:
                raise ValidationError("You cannot edit a lost item handle record that is already approved or cancelled.")
        return super(LostItemsHandle, self).write(vals)

    def unlink(self):
        for record in self:
            if record.state in ['approved', 'cancelled']:
                raise ValidationError("You cannot delete a lost item handle record that is already approved or cancelled.")
        return super(LostItemsHandle, self).unlink()