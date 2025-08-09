from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import datetime

class PerDiemRequest(models.Model):
    _name = 'per.diem.request'
    _description = 'Advance Per-Diem Payment Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'title'

    title = fields.Char(string="Title", required=True, default="New")
    referance = fields.Char(string='Referance', required=True, default="PERDIME")
    date = fields.Date(string='Request Date', required=True, default=fields.Date.today,readonly=True)
    start_date = fields.Date(string="Per Diem Start Date", required=True)
    end_date = fields.Date(string="Per Diem End Date", required=True)
    from_department_id = fields.Many2one('hr.department', string='From Department', default=lambda self: self._get_current_department(), required=True)
    to_department_id = fields.Many2one('hr.department', string='To Department (Approval)', required=True)
    subject = fields.Char(string='Subject', required=True)
    description = fields.Text(string='Description', required=True)
    attachment_ids = fields.Many2many(
            'ir.attachment', string='Attachments',
            help="Attach documents related to this training session.",
            required=True
        )
    line_ids = fields.One2many('per.diem.request.line', 'request_id', string='Per-Diem Lines')
    total_cost = fields.Float(string='Total Request Cost', compute='_compute_total_request_cost', store=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], string='Status', default='draft', required=True)
    is_approver = fields.Boolean(string="Is Approved", compute='_compute_is_approver', store=False)    
    rejection_reason = fields.Text(string="Rejection Reason")
    total_requested_days = fields.Integer(string="Total Requested Day", compute="_compute_total_requested_day")


    @api.model
    def _compute_is_approver(self):
        for record in self:
            record.is_approver = record.to_department_id.manager_id.user_id == self.env.user

    @api.depends('line_ids.total_cost')
    def _compute_total_request_cost(self):
        for record in self:
            record.total_cost = sum(line.total_cost for line in record.line_ids)

    @api.constrains('to_department_id')
    def _onchange_to_department_id(self):
        for record in self:
            if record.to_department_id == record._get_current_department():
                raise ValidationError("You can not Request for the Per Diem. Please contact you department manager.")
            if not record.to_department_id.manager_id:
                raise ValidationError("The selected Department doesn't have a manager. Please contact the Adminstrator")
            if not record.to_department_id.manager_id.user_id:
                raise ValidationError("The selected Department doesn't have a manager. Please contact the Adminstrator")
    
    @api.constrains('attachment_ids')
    def _onchange_attachment_ids(self):
        for record in self:
            if not record.attachment_ids:
                raise ValidationError("Please attach at least one document.")

    @api.onchange('end_date','start_date')
    def _check_date_validation(self):
        for record in self:
            if record.start_date and record.end_date:
                if record.start_date > record.end_date:
                    raise ValidationError("The end date must be after start Date")
                record.total_requested_days = (record.end_date - record.start_date).days + 1
    
    @api.depends("end_date","start_date")
    def _compute_total_requested_day(self):
        for record in self:
            if record.start_date and record.end_date:
                if record.start_date > record.end_date:
                    raise ValidationError("The end date must be after start Date")
                record.total_requested_days = (record.end_date - record.start_date).days + 1
            else:
                record.total_requested_days = 0
    @api.constrains('line_ids')
    def _onchange_line_ids(self):
        for record in self:
            if not record.line_ids:
                raise ValidationError("Please add at least one per-diem line.")

    ## send notification function
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    def _get_current_department(self):
        if self.env.user.id != self.env.user.employee_id.department_id.manager_id.user_id.id:
            raise ValidationError("You can not Request for the Per Diem. Please contact you department manager.")
        return self.env.user.employee_id.department_id


    

    def action_submit(self):
        if self.state != 'draft':
            raise ValidationError("The status of the request should be in draft state")
        if self.from_department_id.manager_id.user_id.id != self.env.uid:
            raise ValidationError("You can not Request for the Per Diem. Please contact you department manager.")
        self.state = 'submitted'
        self.date = fields.Date.today()
        self.referance = self.env['ir.sequence'].next_by_code('per.diem.request')
        self.title = f"Per Diem request from {self.from_department_id.name} on {self.date}"
        title = "Per Diem Request"
        message = f"Per Diem Request from {self.from_department_id.name} has been submitted for approval."
        if self.to_department_id.manager_id.user_id:
            self.send_notification(message=message, user=self.to_department_id.manager_id.user_id, title=title, model=self._name, res_id=self.id)
            self.to_department_id.manager_id.user_id.notify_info(title=title, message=message)
        self.env.user.notify_success(message="Request Submitted successfully",title="Success")


    def validate_before_approval(self):
        for record in self:
            # Check if there are any overlapping per-diem requests for all lines
            for line in record.line_ids:
                overlapping_lines = self.env['per.diem.request.line'].search([
                    ('employee_id', '=', line.employee_id.id),
                    ('start_date', '<=', line.end_date),
                    ('end_date', '>=', line.start_date),
                    ('id', '!=', line.id),
                    ('request_id.state', '=', 'approved')  # Only check approved requests
                ])
                for overlapping_line in overlapping_lines:
                    if overlapping_line.request_id.state == "approved":
                        raise ValidationError(
                            f"Employee {line.employee_id.name} already has an overlapping approved per-diem request."
                        )

            # Ensure total cost is non-zero
            if record.total_cost <= 0:
                raise ValidationError("Total cost of the request must be greater than zero.")

    def action_approve(self):
        if self.state != 'submitted':
            raise ValidationError("The status of the request should be in submitted state")
        
        if self.env.user.id != self.to_department_id.manager_id.user_id.id:
            raise ValidationError("You are not Authorized to Approve the Request")
        self.validate_before_approval()
        self.state = 'approved'
        title = "Per Diem Request"
        message =  f"Your Per Diem Request to {self.to_department_id.name} has been approved."
        if self.from_department_id.manager_id.user_id:
            self.send_notification(
                message=message,
                title=title,
                user=self.from_department_id.manager_id.user_id,
                model=self._name,
                res_id=self.id
                )
            self.from_department_id.manager_id.user_id.notify_info(title=title,message=message)
        
        self.env.user.notify_success(title="Success", message="Request Approve Successfully")
    
    def action_reject(self):
        if self.state != 'submitted':
            raise ValidationError("The status of the request should be in submitted state")
        
        if self.env.user.id != self.to_department_id.manager_id.user_id.id:
            raise ValidationError("You are not Authorized to Reject the Request")
        
        return {
            'name': 'Reject Request',
            'type': 'ir.actions.act_window',
            'res_model': 'wizard.per.diem.reject.request',
            'view_mode': 'form',
            'view_type': 'form',
            'target': 'new',
            'context': {'default_rejection_reason': self.rejection_reason},
        }

class PerDiemRequestLine(models.Model):
    _name = 'per.diem.request.line'
    _description = 'Per-Diem Request Line'

    request_id = fields.Many2one('per.diem.request', string='Per-Diem Request', ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    days = fields.Integer(string='Days on Duty', required=True, related='request_id.total_requested_days', readonly=True)
    daily_rate = fields.Float(string='Daily Per-Diem Rate',compute="_compute_daily_rate", required=True)
    total_cost = fields.Float(string='Total Per-Diem Cost', compute='_compute_total_cost', store=True)
    start_date = fields.Date(string='Start Date', related='request_id.start_date', store=True, readonly=True)
    end_date = fields.Date(string='End Date', related='request_id.end_date', store=True, readonly=True)

    @api.depends('employee_id')
    def _compute_daily_rate(self):
        for record in self:
            if record.employee_id and not record.employee_id.per_diem_payment_rate_id:
                raise ValidationError(f"Please set the Petty Cash Payment Rate for {record.employee_id.name}")
            record.daily_rate = record.employee_id.per_diem_payment_rate_id.rate

    @api.depends('days', 'daily_rate')
    def _compute_total_cost(self):
        for line in self:
            line.total_cost = line.days * line.daily_rate
    
    @api.constrains('employee_id', 'start_date', 'end_date')
    def _check_employee_per_diem_overlap(self):
        for line in self:
            overlapping_lines = self.env['per.diem.request.line'].search([
                ('employee_id', '=', line.employee_id.id),
                ('start_date', '<=', line.end_date),
                ('end_date', '>=', line.start_date),
                ('id', '!=', line.id)  # Exclude the current line to avoid self-check
            ])
            for overlapping_line in overlapping_lines:
                if overlapping_line.request_id.state == "approved":
                    raise ValidationError(
                        f"Employee {line.employee_id.name} already has a per diem request overlapping with the given dates."
                    )