from odoo import models, fields, api
from odoo.exceptions import ValidationError

class Request(models.Model):
    _name = "generic.request"
    _description = "Request"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = "title"
    _order = "create_date desc"

    title = fields.Char(string="Title", required=True)
    requested_by = fields.Many2one('res.users', string="Requested By", default=lambda self: self.env.user, readonly=True)
    requested_by_dep_id = fields.Many2one('hr.department', string="Requested By Department", related='requested_by.employee_id.department_id', readonly=True)
    request_sent_to = fields.Many2one('res.users', string="Request Sent To")
    date_requested = fields.Date(string="Date Requested", default=fields.Date.today, readonly=True)
    description = fields.Text(string="Description", required=True)
    attachment_ids = fields.Many2many(
        'ir.attachment', string='Attachments',
        help="Attach documents related to this request."
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('checked', 'Checked'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], default='draft', string="Request Status", tracking=True)
    prepared_by = fields.Many2one('res.users', string="Prepared By", readonly=True)
    checker = fields.Many2one('hr.employee', string="Checker", required=True)
    approver = fields.Many2one('hr.employee', string="Approver", required=True)
    rejection_reason = fields.Text(string="Rejection Reason")
    amount = fields.Float(string="Petty Cash Amount Requested")
    request_type = fields.Selection([
        ('petty_cash_establishment', 'Petty Cash Establishment'),
        ('petty_cash_replenishment', 'Petty Cash Replenishment'),
        ('petty_cash_payment', 'Petty Cash Payment')
    ], string="Request Type", required=True)
    is_checker = fields.Boolean(compute='_compute_is_checker', string="Is Checker", store=False)
    is_approver = fields.Boolean(compute='_compute_is_approver', string="Is Approver", store=False)
    is_creator = fields.Boolean(compute='_compute_is_creator', string="Is Creator", store=False)
    
    @api.depends('checker')
    def _compute_is_checker(self):
        for record in self:
            record.is_checker = record.checker.user_id == self.env.user

    @api.depends('approver')
    def _compute_is_approver(self):
        for record in self:
            record.is_approver = record.approver.user_id == self.env.user

    @api.depends('requested_by')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.requested_by == self.env.user

    def get_request_type(self, request_type):
        if request_type == 'petty_cash_establishment':
            return "Petty Cash Establishment"
        if request_type == 'petty_cash_replenishment':
            return "Petty Cash Replenishment"
        if request_type == 'petty_cash_payment':
            return "Petty Cash Payment"
        return "Unknown Request Type"

    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })
        user.notify_info(message=message, title=title)


    @api.constrains('amount', 'request_type')
    def _validate_amount(self):
        for record in self:
            if record.amount <= 0:
                raise ValidationError("Please enter a valid amount for the petty cash request.")
            config_settings = self.env['ir.config_parameter'].sudo()
            petty_cash_establishment_limit = float(config_settings.get_param('account.petty_cash_establishment_limit', 0))
            petty_cash_replenishment_limit = float(config_settings.get_param('account.petty_cash_replenishment_limit', 0))
            petty_cash_payment_limit = float(config_settings.get_param('account.petty_cash_payment_limit', 0))

            if record.request_type == 'petty_cash_establishment':
                if petty_cash_establishment_limit <= 0:
                    raise ValidationError("Petty cash establishment limit is not configured. Please contact the administrator.")
                if record.amount > petty_cash_establishment_limit:
                    raise ValidationError(f"Petty cash establishment amount cannot exceed {petty_cash_establishment_limit}.")
            elif record.request_type == 'petty_cash_replenishment':
                if petty_cash_replenishment_limit <= 0:
                    raise ValidationError("Petty cash replenishment limit is not configured. Please contact the administrator.")
                if record.amount > petty_cash_replenishment_limit:
                    raise ValidationError(f"Petty cash replenishment amount cannot exceed {petty_cash_replenishment_limit}.")
            elif record.request_type == 'petty_cash_payment':
                if petty_cash_payment_limit <= 0:
                    raise ValidationError("Petty cash payment limit is not configured. Please contact the administrator.")
                if record.amount > petty_cash_payment_limit:
                    raise ValidationError(f"Petty cash payment amount cannot exceed {petty_cash_payment_limit}.")

    def action_submit(self):
        for record in self:
            if record.state != 'draft':
                raise ValidationError("Only draft requests can be submitted.")
            if record.requested_by != self.env.user:
                raise ValidationError("Only the requester can submit the request.")
            record.state = 'submitted'
            record.prepared_by = self.env.user
            record.date_requested = fields.Date.today()
            record.title = f"{record.get_request_type(record.request_type)} Request by {record.requested_by.name} on {record.date_requested}"
            message = f"New {record.request_type} request from {record.requested_by.name} needs your review."
            title = f"{record.get_request_type(record.request_type)} Request"
            self.env.user.notify_success(message="Request submitted successfully", title="Success")
            if record.checker.user_id:
                record.send_notification(message=message, user=record.checker.user_id, title=title, model=self._name, res_id=record.id)

    def action_check(self):
        for record in self:
            if record.state != 'submitted':
                raise ValidationError("You can only check a request in the 'Submitted' state.")
            if self.env.user != record.checker.user_id:
                raise ValidationError("You are not authorized to check this request.")
            record.state = 'checked'
            message = f"{record.request_type} request from {record.requested_by.name} needs your approval."
            title = f"{record.get_request_type(record.request_type)} Request"
            self.env.user.notify_success(message="Request checked successfully", title="Success")
            record.send_notification(message=message, user=record.prepared_by, title=title, model=self._name, res_id=record.id)
            if record.approver.user_id:
                record.send_notification(message=message, user=record.approver.user_id, title=title, model=self._name, res_id=record.id)

    def action_approve(self):
        for record in self:
            if record.state != 'checked':
                raise ValidationError("You can only approve a request in the 'Checked' state.")
            if self.env.user != record.approver.user_id:
                raise ValidationError("You are not authorized to approve this request.")
            record.state = 'approved'
            message = f"{record.request_type} request from {record.requested_by.name} has been approved."
            title = f"{record.get_request_type(record.request_type)} Request"
            self.env.user.notify_success(message="Request approved successfully", title="Success")
            record.send_notification(message=message, user=record.prepared_by, title=title, model=self._name, res_id=record.id)
            if record.request_sent_to:
                record.send_notification(message=message, user=record.request_sent_to, title=title, model=self._name, res_id=record.id)
                
    def action_reset_to_draft(self):
        for record in self:
            if record.state != 'rejected':
                raise ValidationError("Only rejected requests can be reset to draft.")
            if record.requested_by != self.env.user:
                raise ValidationError("Only the requester can reset the request to draft.")
            record.state = 'draft'
            message = f"{record.request_type} request from {record.requested_by.name} has been reset to draft."
            title = f"{record.get_request_type(record.request_type)} Request"
            self.env.user.notify_success(message="Request reset to draft successfully", title="Success")
            if record.checker.user_id:
                record.send_notification(message=message, user=record.checker.user_id, title=title, model=self._name, res_id=record.id)

    def action_reject(self):
        for record in self:
            if record.state not in ['submitted', 'checked']:
                raise ValidationError("You can only reject a request in the 'Submitted' or 'Checked' state.")
            return {
                'name': 'Reject Request',
                'type': 'ir.actions.act_window',
                'res_model': 'wizard.reject.request',
                'view_mode': 'form',
                'view_type': 'form',
                'target': 'new',
                'context': {'default_rejection_reason': record.rejection_reason},
            }