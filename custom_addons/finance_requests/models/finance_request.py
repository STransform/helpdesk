from odoo import models, fields, api
from odoo.exceptions import ValidationError

class Request(models.Model):
    _name = "generic.request"
    _description = "Request"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = "title"
    _order = "create_date desc"

    title = fields.Char(string="Title", required=True)
    requested_by = fields.Many2one('res.users', string="Requested By", default=lambda self: self.env.user)
    requested_by_dep_id = fields.Many2one('hr.department', string="Requested By Department", related='requested_by.department_id', readonly=True)
    requested_dep_id = fields.Many2one('hr.department', string="Requested Department")
    requested_to = fields.Many2one('res.users', string="Requested To",related='requested_dep_id.manager_id.user_id', readonly=True)
    request_sent_to = fields.Many2one('res.users', string="Request Sent To")
    date_requested = fields.Date(string="Date Requested", default=fields.Date.today)
    description = fields.Text(string="Description", required=True)
    attachment_ids = fields.Many2many(
            'ir.attachment', string='Attachments',
            help="Attach documents related to this training session.",
        )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], default='draft', string="Request Status")

    is_approver = fields.Boolean(string="Is Approved", compute='_compute_is_approver', store=False)

    rejection_reason = fields.Text(string="Rejection Reason")
    amount = fields.Float(string="Petty Cash Amount Requested")
    request_type = fields.Selection([
        ('petty_cash_establishment', 'Petty Cash Establishment'),
        ('petty_cash_replenishment',"Petty Cash Replenishment"),
        ('petty_cash_payment','Petty Cash Payment'),
    ], string="Request Type", required=True)


    def get_request_type(self, request_type):
        if request_type == 'petty_cash_establishment':
            return "Petty Cash Establishment"
        if request_type == 'petty_cash_replenishment':
            return "Petty Cash Replenishment"
        if request_type == 'petty_cash_payment':
            return "Petty Cash Payment"
        return "Unknown Request Type"
     # add notification function 
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    @api.model
    def _compute_is_approver(self):
        for record in self:
            record.is_approver = record.requested_to == self.env.user
    
    @api.onchange('requested_dep_id')
    def _onchange_requested_dep_id(self):
        if self.requested_dep_id and not self.requested_dep_id.manager_id:
            raise ValidationError("The selected department does not have a manager.")
        if self.requested_dep_id and not self.requested_dep_id.manager_id.user_id:
            raise ValidationError("The manager of the selected department does not have a user.")
        
        self.requested_to = self.requested_dep_id.manager_id.user_id

    @api.constrains('attachment_ids')
    def _onchange_attachment_ids(self):
        if self.request_type and self.request_type in ['petty_cash_payment','petty_cash_replenishment']:
            if len(self.attachment_ids) <= 0:
                if self.request_type == 'petty_cash_payment':
                    raise ValidationError("Please attach the  petty cash payment requisition document.")
                if self.request_type == 'petty_cash_replenishment':
                    raise ValidationError("Please attach the payment documents.")
    
    @api.constrains('amount')
    def _onchange_petty_cash_amount(self):
            if self.amount <= 0:
                raise ValidationError("Please enter Valid the amount of petty cash requested.")
    
    @api.constrains('amount', 'request_type')
    def _validate_petty_cash_amount(self):
        # Get the configuration settings for petty cash limits
        config_settings = self.env['ir.config_parameter'].sudo()
        petty_cash_establishment_limit = float(config_settings.get_param('account.petty_cash_establishment_limit'))
        petty_cash_replenishment_limit = float(config_settings.get_param('account.petty_cash_replenishment_limit'))
        petty_cash_payment_limit = float(config_settings.get_param('account.petty_cash_payment_limit'))

        # Perform the validation based on the request type
        if self.request_type == 'petty_cash_establishment':
            if petty_cash_establishment_limit <= 0:
                raise ValidationError("Petty cash establishment limit is not configured. Please Contact the Administrator")
            if self.amount > petty_cash_establishment_limit:
                raise ValidationError(f"Petty cash establishment amount cannot exceed {petty_cash_establishment_limit}.")
        
        elif self.request_type == 'petty_cash_replenishment':
            if petty_cash_replenishment_limit <= 0:
                raise ValidationError("Petty cash replenishment limit is not configured. Please Contact the Administrator")
            if self.amount > petty_cash_replenishment_limit:
                raise ValidationError(f"Petty cash replenishment amount cannot exceed {petty_cash_replenishment_limit}.")
        
        elif self.request_type == 'petty_cash_payment':
            if petty_cash_payment_limit <= 0:
                raise ValidationError("Petty cash payment limit is not configured. Please Contact the Administrator")
            if self.amount > petty_cash_payment_limit:
                raise ValidationError(f"Petty cash payment amount cannot exceed {petty_cash_payment_limit}.")

    def submit_request(self):
        if self.state != 'draft':
            raise ValidationError("Only draft requests can be submitted.")
        if self.requested_by != self.env.user:
            raise ValidationError("Only the requester can submit the request.")

        self.date_requested = fields.Date.today()
        self.state = 'submitted'
        self.env.user.notify_success(message="Request Submitted",title="Success")
        message = f"Employee {self.requested_by.name} has Requested a {self.request_type} Request. Please review or take necessary action."
        title = f"{self.request_type} Request"
        if self.requested_to:
            self.requested_to.notify_success(message=message, title=title)
            self.send_notification(message=message, user=self.requested_to, title=title, model=self._name, res_id=self.id)


    def approve_request(self):

        return {
            'name': 'Approve Request',
            'type': 'ir.actions.act_window',
            'res_model': 'wizard.approve.request',
            'view_mode': 'form',
            'view_type': 'form',
            'target': 'new',
            'context': {
                'default_request_sent_to': self.request_sent_to.id,
            },
        }
    
    
    def reject_request(self):

        return {
            'name': 'Reject Request',
            'type': 'ir.actions.act_window',
            'res_model': 'wizard.reject.request',
            'view_mode': 'form',
            'view_type': 'form',
            'target': 'new',
            'context': {'default_rejection_reason': self.rejection_reason},
        }