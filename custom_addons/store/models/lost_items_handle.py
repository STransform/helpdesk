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
        ('in_progress', 'In Progress'),
        ('approved', 'Approved'),
        ('cancelled', 'Cancelled'),
    ], string='Status', readonly=True, copy=False, index=True, default='draft')
    category = fields.Selection([
        ('fixed', 'Fixed'),
        ('nonfixed', 'Non-Fixed'),
    ], string='Category', default="fixed", required=True, readonly=True)
    handling_method = fields.Selection([
        ('payment', 'Payment'),
        ('replacement', 'Replacement'),
        ('tolerate', 'Tolerate'),
    ], string='Handling Method', required=True, readonly=True, states={'draft': [('readonly', False)]})
    attachment_ids = fields.One2many(
        'ir.attachment', 'res_id',
        string='Proof of Payment',
        domain=[('res_model', '=', 'lost.items.handle'), ('res_field', '=', False)],
        help="Attachments for proof of payment or other documents."
    )
    payment_amount = fields.Float(string='Payment Amount', help="Enter the amount paid as per the proof of payment.")
    total_amount = fields.Float(
        string='Total Amount Owed',
        compute='_compute_total_amount',
        store=True,
        help="Total amount owed based on lost items."
    )
    lost_item_count = fields.Integer(
        string='Lost Item Incidents',
        compute='_compute_lost_item_count',
        help="Number of lost item incidents for this employee."
    )
    last_reminder_date = fields.Date(string='Last Reminder Date', readonly=True)
    purchase_order_id = fields.Many2one('purchase.order', string='Replacement Purchase Order', readonly=True)
    tolerate_reason = fields.Text(string='Tolerate Reason', readonly=True, states={'in_progress': [('readonly', False)]})

    @api.depends('lost_item_handle_line_ids.total_price')
    def _compute_total_amount(self):
        for record in self:
            record.total_amount = sum(line.total_price for line in record.lost_item_handle_line_ids)

    @api.depends('employee_id')
    def _compute_lost_item_count(self):
        for record in self:
            record.lost_item_count = self.env['lost.items.handle'].search_count([
                ('employee_id', '=', record.employee_id.id),
                ('state', 'not in', ['draft', 'cancelled'])
            ])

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
            record.state = 'in_progress'
            service_manager = record.manager_id.user_id
            title = f"Lost Item Handling Method Chosen: {record.handling_method.capitalize()}"
            message = f"The handling method for {record.name} has been set to {record.handling_method.capitalize()}. Please proceed accordingly."
            self.send_notification(message, service_manager, title, model=self._name, res_id=self.id)

    def action_process_handling(self):
        for record in self:
            if record.state != 'in_progress':
                raise ValidationError(_("This action is only available in In Progress state."))
            if record.handling_method == 'payment':
                proof_attachments = record.attachment_ids.filtered(
                    lambda att: att.res_model == 'lost.items.handle' and att.res_id == record.id
                )
                if not proof_attachments:
                    raise ValidationError(_("Please upload a proof of payment document."))
                if not record.payment_amount:
                    raise ValidationError(_("Please enter the payment amount."))
                if record.payment_amount != record.total_amount:
                    raise ValidationError(
                        _("The entered payment amount (%s) does not match the total amount owed (%s).") % 
                        (record.payment_amount, record.total_amount)
                    )
            elif record.handling_method == 'replacement':
                if not record.purchase_order_id:
                    # Find a vendor with supplier category
                    vendor = self.env['res.partner'].search([('supplier_rank', '>', 0)], limit=1)
                    if not vendor:
                        raise ValidationError(_("No vendor found. Please configure a supplier in the system."))
                    purchase_order = self.env['purchase.order'].create({
                        'partner_id': vendor.id,
                        'order_line': [(0, 0, {
                            'product_id': line.product_id.id,
                            'product_qty': line.quantity_lost,
                            'price_unit': line.price_unit,
                        }) for line in record.lost_item_handle_line_ids],
                    })
                    record.purchase_order_id = purchase_order.id
                    # Only update stock when purchase order is created
                    warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
                    if warehouse:
                        stock_location = warehouse.lot_stock_id
                        for line in record.lost_item_handle_line_ids:
                            self.env['stock.quant']._update_available_quantity(
                                line.product_id,
                                stock_location,
                                line.quantity_lost
                            )
            elif record.handling_method == 'tolerate':
                if not record.tolerate_reason:
                    raise ValidationError(_("Please provide a reason for tolerating the lost item."))
                # Only reduce from user card, do not update stock
            # For payment and tolerate, only reduce from user card, do not update stock
            if record.handling_method in ['payment', 'tolerate']:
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

    def action_approve(self):
        for record in self:
            if record.state != 'in_progress':
                raise ValidationError(_("This action is only available in In Progress state."))
            if record.handling_method == 'payment':
                proof_attachments = record.attachment_ids.filtered(
                    lambda att: att.res_model == 'lost.items.handle' and att.res_id == record.id
                )
                if not proof_attachments:
                    raise ValidationError(_("No proof of payment attachment found."))
            elif record.handling_method == 'replacement':
                if not record.purchase_order_id:
                    raise ValidationError(_("No purchase order found for this replacement."))
                if record.purchase_order_id.state not in ['purchase', 'done']:
                    self._cr.execute("SELECT state FROM purchase_order WHERE id = %s", (record.purchase_order_id.id,))
                    po_state = self._cr.fetchone()[0]
                    _logger.info("Purchase Order %s state: %s", record.purchase_order_id.name, po_state)
                    raise ValidationError(
                        _("The purchase order %s is in state '%s'. Please confirm and receive it in the Purchase module before proceeding.") % 
                        (record.purchase_order_id.name, po_state)
                    )
            elif record.handling_method == 'tolerate':
                if not record.tolerate_reason:
                    raise ValidationError(_("Tolerate reason is required for approval."))
            
            # Common inventory adjustment
            for line in record.lost_item_handle_line_ids:
                user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                if user_card:
                    product_line = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id)
                    if product_line:
                        product_line[0].quantity -= line.quantity_lost
                        if product_line[0].quantity <= 0:
                            product_line[0].unlink()
                warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
                if warehouse:
                    stock_location = warehouse.lot_stock_id
                    self.env['stock.quant']._update_available_quantity(
                        line.product_id, 
                        stock_location, 
                        line.quantity_lost
                    )
            
            record.state = 'approved'
            title = f"Lost Item Approved: {record.handling_method.capitalize()}"
            message = f"The lost item {record.name} has been approved via {record.handling_method.capitalize()}."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)

    def action_cancel(self):
        for record in self:
            if record.state == 'approved':
                raise ValidationError(_("Cannot cancel an approved record."))
            record.state = 'cancelled'
            if record.purchase_order_id:
                if record.purchase_order_id.state in ['draft', 'sent']:
                    try:
                        record.purchase_order_id.button_cancel()
                        _logger.info("Purchase Order %s cancelled successfully", record.purchase_order_id.name)
                    except Exception as e:
                        _logger.error("Failed to cancel Purchase Order %s: %s", record.purchase_order_id.name, str(e))
                        raise ValidationError(_("Failed to cancel Purchase Order %s: %s") % (record.purchase_order_id.name, str(e)))
                else:
                    _logger.info("Purchase Order %s not cancelled as it is in state: %s", record.purchase_order_id.name, record.purchase_order_id.state)
            title = "Lost Item Cancelled"
            message = f"The lost item handling for {record.name} has been cancelled."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)

    @api.model
    def _cron_send_payment_reminders(self):
        unpaid_records = self.search([
            ('handling_method', '=', 'payment'),
            ('state', 'in', ['draft', 'in_progress']),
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