from odoo import models, fields, api
from odoo.exceptions import ValidationError

class PettyCashEstablishment(models.Model):
    _name = "petty.cash.establishment"
    _description = "Petty Cash Establishment" 
    _order = "create_date desc"
    _inherit = ['mail.thread','mail.activity.mixin']
    _rec_name = 'paid_to_employee'

    establishment_line_ids = fields.One2many(
        'petty.cash.establishment.line', 'establishment_id', string="Establishment Lines"
    )
    request_id = fields.Many2one('generic.request', string="Request", required=True, tracking=True, domain= ['|',('request_type', '=', 'petty_cash_establishment'),('request_type', '=', 'petty_cash_replenishment'), ('state', '=', 'approved')])
    request_type = fields.Selection(related='request_id.request_type', string="Request Type", store=True)
    paid_to_employee = fields.Many2one('hr.employee', string="Paid To Employee", required=True)
    date = fields.Date(string="Date", default=fields.Date.today, required=True)
    bank_account = fields.Many2one('res.partner.bank', string="Bank Account", required=True)
    cheque_number = fields.Char(string="Cheque Number")
    purpose_of_payment = fields.Char(string="Purpose of Payment", required=True)
    petty_cash_amount = fields.Float(string="Petty Cash Amount", related='request_id.amount', required=True)
    amount_in_words = fields.Char(string="Amount in Words", compute='_compute_amount_in_words', store=True)
    attachment_ids = fields.Many2many(
        'ir.attachment', string='Attachments',
        help="Attach documents related to this petty cash establishment.",
    )
    journal_id = fields.Many2one(
        'account.journal', 
        string="Journal", required=True,     
        default=lambda self: self.env.ref('petty_cash_establishment.journal_petty_cash', 
        raise_if_not_found=False), 
        help="The journal to post this establishment."
    )

    approver = fields.Many2one('hr.employee', string="Approver",required=True)
    checker = fields.Many2one('hr.employee', string="Checker",required=True)
    state = fields.Selection([                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          
        ('draft', 'Draft'),
        ('requested', 'Requested'),                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         
        ('checked', 'Checked'),
        ('authorized', 'Authorized'),
        ('paid', 'Paid'),
        ('posted', 'Posted'),
        ('rejected', 'Rejected')
    ], default='draft', string="Petty Cash Establishment Status", tracking=True)
    rejection_reason = fields.Text(string="Rejection Reason")
    prepared_by = fields.Many2one('res.users', string="Created By")
    approved_by = fields.Many2one('res.users', string="Authorized By")
    checked_by = fields.Many2one('res.users', string="Checked By")
    recieved_by = fields.Many2one('res.users', string="Recieved By")
    is_checker = fields.Boolean(compute='_compute_is_checker', string="Is Checker", store=False)
    is_approver = fields.Boolean(compute='_compute_is_approver', string="Is Approver", store=False)
    is_receiver = fields.Boolean(compute='_compute_is_receiver', string="Is Reciever", store=False)
    is_creator = fields.Boolean(compute='_compute_is_creator', string="Is Creator", store=False)


    def send_notification(self, message, user, title,model,res_id):
        """
        Send a notification to a specific user.
        
        Args:
            message (str): The notification message
            user (res.users): The user to notify
            title (str): The notification title
            model (str): The model name
            res_id (int): The record ID
        """
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model':model,
            'action_res_id': res_id
        })

    @api.onchange('request_id')
    def _onchange_request(self):
        if self.request_id:
            if self.request_id.state != 'approved':
                raise ValidationError("The selected request is not approved.")
            if self.request_id.request_type not in ['petty_cash_establishment','petty_cash_replenishment']:
                raise ValidationError("The selected request is not correct Type for creating this voucher.")
            if self.paid_to_employee.user_id and self.paid_to_employee.user_id != self.request_id.requested_by:
                raise ValidationError("The selected request does not belong to the selected employee.")
            if self.request_id.request_sent_to.id != self.env.user.id:
                raise ValidationError("You are not Authorized to refer this Request")

    @api.depends('petty_cash_amount')
    def _compute_amount_in_words(self):
        currency_id = self.env.company.currency_id
        for record in self:
            if not currency_id:
                raise ValidationError("Please add the Currecy to Your Company Information")
            if record.petty_cash_amount > 0:
                record.amount_in_words = currency_id.amount_to_text(record.petty_cash_amount)
            else:
                record.amount_in_words = ""

    @api.depends('checker')
    def _compute_is_checker(self):
        for record in self:
            record.is_checker = record.checker.user_id == self.env.user
    
    @api.depends('approver')
    def _compute_is_approver(self):
        for record in self:
            record.is_approver = record.approver.user_id == self.env.user
    
    @api.depends('paid_to_employee')
    def _compute_is_receiver(self):
        for record in self:
            record.is_receiver = record.paid_to_employee.user_id == self.env.user

    @api.depends('prepared_by')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.prepared_by == self.env.user

    @api.constrains('establishment_line_ids', 'petty_cash_amount')
    def _check_debit_credit_balance(self):
        """
        Ensure that Total Debit equals Total Credit and both equal the Petty Cash Amount.
        """
        for record in self:
            total_debit = sum(line.debit_amount for line in record.establishment_line_ids)
            total_credit = sum(line.credit_amount for line in record.establishment_line_ids)
            
            if not record.establishment_line_ids:
                raise ValidationError("Please add at least one line to the establishment lines.")

            if total_debit != total_credit:
                raise ValidationError(
                    f"Total Debit ({total_debit}) must be equal to Total Credit ({total_credit})."
                )
            
            if total_debit != record.petty_cash_amount:
                raise ValidationError(
                    f"Total Debit ({total_debit}) and Total Credit ({total_credit}) must match the Petty Cash Amount ({record.petty_cash_amount})."
                )

    def action_request(self):
        if self.state != 'draft':
            raise ValidationError("You can only request a petty cash establishment in the 'Draft' state.")
        
        self.state = 'requested'
        self.prepared_by = self.env.user.id
        message = f"New petty cash establishment request for {self.paid_to_employee.name} needs your review"
        title = "Petty Cash Establishment"
        self.env.user.notify_info(message="Request submitted successfully", title="Success")

        if self.checker.user_id:
            self.send_notification(
                title=title,
                message=message,
                user=self.checker.user_id,
                model=self._name,
                res_id=self.id
            )
            self.checker.user_id.notify_info(message=message, title=title)


    def action_check(self):

        if self.state != 'requested':
            raise ValidationError("You can only check a petty cash establishment in the 'Requested' state.")
        if self.env.user.id != self.checker.user_id.id:
            raise ValidationError("You are not authorized to check this request.")

        self.state = 'checked'
        self.checked_by = self.env.user.id
        message = f"Petty cash establishment request for {self.paid_to_employee.name} needs your approval"
        title = "Petty Cash Establishment"
        self.env.user.notify_success(message="Request Checked successfully", title="Success")
        self.send_notification(
            title= title,
            message=message,
            user=self.prepared_by,
            model=self._name,
            res_id=self.id
        )
        self.prepared_by.notify_info(message=message, title=title)

        if self.approver.user_id:
            self.send_notification(
                title=title,
                message=message,
                user=self.approver.user_id,
                model=self._name,
                res_id=self.id
            )
            self.approver.user_id.notify_info(message=message, title=title)
        

    def action_authorize(self):
        if self.state != 'checked':
            raise ValidationError("You can only authorize a petty cash establishment in the 'Checked' state.")
        if self.env.user.id != self.approver.user_id.id:
            raise ValidationError("You are not authorized to authorize this request.")
        
        self.state = 'authorized'
        self.approved_by = self.env.user.id
        message = f"Petty cash establishment request for {self.paid_to_employee.name} has been authorized"
        title = "Petty Cash Establishment"
        self.env.user.notify_success(message="Request Authorized successfully", title="Success")
        self.send_notification(
            title= title,
            message=message,
            user=self.prepared_by,
            model=self._name,
            res_id=self.id
        )
        self.prepared_by.notify_info(message=message, title=title)


        if self.paid_to_employee.user_id:
            self.send_notification(
                title= title,
                message=message,
                user=self.paid_to_employee.user_id,
                model=self._name,
                res_id=self.id
            )   
            self.paid_to_employee.user_id.notify_info(message=message, title=title)
        
    def action_receive(self):
        if self.state != 'authorized':
            raise ValidationError("You can only receive a petty cash establishment in the 'Authorized' state.")

        self.state = 'paid'
        self.recieved_by = self.env.user.id
        message = f"Petty cash establishment request for {self.paid_to_employee.name} has been received"
        title = "Petty Cash Establishment"
        self.env.user.notify_success(message="Request Received successfully", title="Success")
        self.send_notification(
            title= title,
            message=message,
            user=self.prepared_by,
            model=self._name,
            res_id=self.id
        )
        self.prepared_by.notify_info(message=message, title=title)

    def action_reject(self):
        if self.state not in ['requested', 'checked']:
            raise ValidationError("You can only reject a petty cash establishment in the 'Requested' or 'Checked' state.")
        return {
        'name': 'Reject Request',
        'type': 'ir.actions.act_window',
        'res_model': 'petty.cash.establishment.rejection.reason.wizard',
        'view_mode': 'form',
        'view_type': 'form',
        'target': 'new',
        'context': {'default_rejection_reason': self.rejection_reason},
    }
    
    
    def post_to_journal(self):
        """
        Post a journal entry for the petty cash establishment.
        """
        for record in self:
            if record.state != 'paid':
                raise ValidationError("You can only post a journal entry for an establishment in the 'Paid' state.")
            if not record.is_creator:
                raise ValidationError("Only the creator can post the journal entry.")

            # Prepare journal entry lines
            move_lines = []
            for line in record.establishment_line_ids:
                move_lines.append((0, 0, {
                    'account_id': line.account_id.id,
                    'name': f"Petty Cash Establishment - {record.paid_to_employee.name}",
                    'debit': line.debit_amount,
                    'credit': line.credit_amount,
                }))

            
            # Create and post the journal entry
            journal_entry = self.env['account.move'].create({
                'journal_id': record.journal_id.id,
                'date': record.date,
                'ref': f"Petty Cash Establishment - {record.paid_to_employee.name}",
                'line_ids': move_lines,
            })
            journal_entry.action_post()

            # Log the journal entry creation
            record.message_post(body=f"Journal Entry {journal_entry.name} posted successfully.")

            record.state = 'posted'

    
class PettyCashEstablishmentLine(models.Model):
    _name = "petty.cash.establishment.line"
    _description = "Petty Cash Establishment Line"

    establishment_id = fields.Many2one(
        'petty.cash.establishment', string="Petty Cash Establishment", required=True, ondelete="cascade"
    )
    account_id = fields.Many2one('account.account', string="Account", required=True)
    debit_amount = fields.Float(string="Debit Amount", required=True)
    credit_amount = fields.Float(string="Credit Amount", required=True)
    
    @api.onchange('debit_amount')
    def _onchange_debit_credit(self):
        """ This method ensures that when one amount is entered, the other is set to 0 """
        if self.debit_amount != 0:
            self.credit_amount = 0.0
    @api.onchange('credit_amount')
    def _onchange_credit_debit(self):
        """ This method ensures that when one amount is entered, the other is set to 0 """
        if self.credit_amount != 0:
            self.debit_amount = 0.0