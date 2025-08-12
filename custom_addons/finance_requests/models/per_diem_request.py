from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class PerDiemRequest(models.Model):
    _name = 'per.diem.request'
    _description = 'Advance Per-Diem Payment Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'title'
    _order = 'create_date desc'

    title = fields.Char(string="Title", required=True, default="New")
    reference = fields.Char(string='Reference', required=True, default="PERDIEM")
    date = fields.Date(string='Request Date', required=True, default=fields.Date.today, readonly=True)
    start_date = fields.Date(string="Per Diem Start Date", required=True)
    end_date = fields.Date(string="Per Diem End Date", required=True)
    from_department_id = fields.Many2one('hr.department', string='From Department', default=lambda self: self._get_current_department(), required=True)
    subject = fields.Char(string='Subject', required=True)
    description = fields.Text(string='Description', required=True)
    attachment_ids = fields.Many2many(
        'ir.attachment', string='Attachments',
        help="Attach documents related to this per-diem request."
    )
    line_ids = fields.One2many('per.diem.request.line', 'request_id', string='Per-Diem Lines')
    line_count = fields.Integer(string="Line Count", compute='_compute_line_count', store=False)
    total_cost = fields.Float(string='Total Request Cost', compute='_compute_total_request_cost', store=True)
    total_requested_days = fields.Integer(string="Total Requested Days", compute="_compute_total_requested_days", store=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('checked', 'Checked'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], string='Status', default='draft', required=True, tracking=True)
    prepared_by = fields.Many2one('res.users', string="Prepared By", readonly=True, default=lambda self: self.env.user)
    checker = fields.Many2one('hr.employee', string="Checker", required=True)
    approver = fields.Many2one('hr.employee', string="Approver", required=True)
    rejection_reason = fields.Text(string="Rejection Reason")
    is_checker = fields.Boolean(compute='_compute_is_checker', string="Is Checker", store=False)
    is_approver = fields.Boolean(compute='_compute_is_approver', string="Is Approver", store=False)
    is_creator = fields.Boolean(compute='_compute_is_creator', string="Is Creator", store=False)
    settlement_ids = fields.One2many('per.diem.settlement', 'per_diem_request_id', string='Settlements')
    count_settlement = fields.Integer(string="Settlement Count", compute='_compute_settlement_count', store=False)

    @api.depends('settlement_ids')
    def _compute_settlement_count(self):
        for record in self:
            record.count_settlement = len(record.settlement_ids)

    
    def action_create_settlement(self):
        self.ensure_one()
        if self.state != 'approved':
            raise ValidationError("The per-diem request must be approved before creating a settlement.")
        existing_settlements = self.env['per.diem.settlement'].search([
            ('per_diem_request_id', '=', self.id),
            ('employee_id', 'in', self.line_ids.mapped('employee_id').ids)
        ])
        existing_employee_ids = existing_settlements.mapped('employee_id').ids
        for line in self.line_ids:
            if line.employee_id.id not in existing_employee_ids:
                settlement = self.env['per.diem.settlement'].create({
                    'per_diem_request_id': self.id,
                    'employee_id': line.employee_id.id,
                    'date': fields.Date.today(),
                    'description': f"Settlement for {line.employee_id.name} from per-diem request {self.title}",
                })
                self.env['per.diem.settlement.line'].create({
                    'settlement_id': settlement.id,
                    'date': fields.Date.today(),
                    'reason': f"Initial settlement line for {line.employee_id.name}",
                    'received_amount': line.total_cost,
                    'expense_amount': line.total_cost,
    
                })
            else:
                raise ValidationError(f"A settlement already exists for employee {line.employee_id.name} for this per-diem request.")

    def action_view_settlement(self):
        self.ensure_one()
        return {
            'name': _('Settlements'),
            'view_mode': 'list,form',
            'res_model': 'per.diem.settlement',
            'type': 'ir.actions.act_window',
            'domain': [('per_diem_request_id', '=', self.id)],
            'context': {'default_per_diem_request_id': self.id},
        }

    @api.depends('checker')
    def _compute_is_checker(self):
        for record in self:
            record.is_checker = record.checker.user_id == self.env.user if record.checker and record.checker.user_id else False

    @api.depends('approver')
    def _compute_is_approver(self):
        for record in self:
            record.is_approver = record.approver.user_id == self.env.user if record.approver and record.approver.user_id else False

    @api.depends('prepared_by')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.prepared_by == self.env.user

    @api.depends('line_ids')
    def _compute_line_count(self):
        for record in self:
            record.line_count = len(record.line_ids)

    @api.depends('line_ids.total_cost')
    def _compute_total_request_cost(self):
        for record in self:
            record.total_cost = sum(line.total_cost for line in record.line_ids)

    @api.depends('start_date', 'end_date')
    def _compute_total_requested_days(self):
        for record in self:
            if record.start_date and record.end_date:
                if record.start_date > record.end_date:
                    raise ValidationError("The end date must be after the start date.")
                record.total_requested_days = (record.end_date - record.start_date).days + 1
            else:
                record.total_requested_days = 0

    @api.constrains('line_ids')
    def _check_line_ids(self):
        for record in self:
            if not record.line_ids:
                raise ValidationError("Please add at least one per-diem line.")

    @api.constrains('from_department_id')
    def _check_from_department(self):
        for record in self:
            if not record.from_department_id.manager_id or not record.from_department_id.manager_id.user_id:
                raise ValidationError("The selected department doesn't have a manager. Please contact the administrator.")
            if record.from_department_id.manager_id.user_id != self.env.user:
                raise ValidationError("Only the department manager can create a per-diem request.")

    @api.constrains('checker', 'approver')
    def _check_roles(self):
        for record in self:
            if not record.checker.user_id:
                raise ValidationError("The checker must have an associated user.")
            if not record.approver.user_id:
                raise ValidationError("The approver must have an associated user.")

    def _get_current_department(self):
        department = self.env.user.employee_id.department_id
        if not department or not department.manager_id or department.manager_id.user_id != self.env.user:
            raise ValidationError("Only the department manager can create a per-diem request.")
        return department

    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })
        user.notify_info(message=message, title=title)

    def action_view_lines(self):
        self.ensure_one()
        return {
            'name': 'Per-Diem Lines',
            'type': 'ir.actions.act_window',
            'res_model': 'per.diem.request.line',
            'view_mode': 'list,form',
            'domain': [('request_id', '=', self.id)],
            'context': {'default_request_id': self.id},
            'target': 'current',
        }
    
    def action_reset_to_draft(self):
        for record in self:
            if record.state != 'rejected':
                raise ValidationError("Only rejected requests can be reset to draft.")
            if record.prepared_by != self.env.user:
                raise ValidationError("Only the requester can reset the request to draft.")
            record.state = 'draft'
            message = f"request from {record.prepared_by.name} has been reset to draft."
            title = f"Request"
            self.env.user.notify_success(message="Request reset to draft successfully", title="Success")
            if record.checker.user_id:
                record.send_notification(message=message, user=record.checker.user_id, title=title, model=self._name, res_id=record.id)

    def action_submit(self):
        for record in self:
            if record.state != 'draft':
                raise ValidationError("Only draft requests can be submitted.")
            if record.from_department_id.manager_id.user_id != self.env.user:
                raise ValidationError("Only the department manager can submit the request.")
            record.state = 'submitted'
            record.prepared_by = self.env.user
            record.date = fields.Date.today()
            record.reference = self.env['ir.sequence'].next_by_code('per.diem.request') or 'PERDIEM'
            record.title = f"Per Diem request from {record.from_department_id.name} on {record.date}"
            message = f"New per-diem request from {record.from_department_id.name} needs your review."
            title = "Per Diem Request"
            self.env.user.notify_success(message="Request submitted successfully", title="Success")
            if record.checker.user_id:
                record.send_notification(message=message, user=record.checker.user_id, title=title, model=self._name, res_id=record.id)

    def validate_before_approval(self):
        for record in self:
            for line in record.line_ids:
                overlapping_lines = self.env['per.diem.request.line'].search([
                    ('employee_id', '=', line.employee_id.id),
                    ('start_date', '<=', line.end_date),
                    ('end_date', '>=', line.start_date),
                    ('id', '!=', line.id),
                    ('request_id.state', '=', 'approved')
                ])
                for overlapping_line in overlapping_lines:
                    raise ValidationError(
                        f"Employee {line.employee_id.name} already has an overlapping approved per-diem request."
                    )
            if record.total_cost <= 0:
                raise ValidationError("Total cost of the request must be greater than zero.")

    def action_check(self):
        for record in self:
            if record.state != 'submitted':
                raise ValidationError("You can only check a request in the 'Submitted' state.")
            if not record.checker.user_id or self.env.user != record.checker.user_id:
                raise ValidationError("You are not authorized to check this request.")
            record.state = 'checked'
            message = f"Per-diem request from {record.from_department_id.name} needs your approval."
            title = "Per Diem Request"
            self.env.user.notify_success(message="Request checked successfully", title="Success")
            record.send_notification(message=message, user=record.prepared_by, title=title, model=self._name, res_id=record.id)
            if record.approver.user_id:
                record.send_notification(message=message, user=record.approver.user_id, title=title, model=self._name, res_id=record.id)

    def action_approve(self):
        for record in self:
            if record.state != 'checked':
                raise ValidationError("You can only approve a request in the 'Checked' state.")
            if not record.approver.user_id or self.env.user != record.approver.user_id:
                raise ValidationError("You are not authorized to approve this request.")
            record.validate_before_approval()
            record.state = 'approved'
            message = f"Per-diem request from {record.from_department_id.name} has been approved."
            title = "Per Diem Request"
            self.env.user.notify_success(message="Request approved successfully", title="Success")
            record.send_notification(message=message, user=record.prepared_by, title=title, model=self._name, res_id=record.id)

    def action_reject(self):
        for record in self:
            if record.state not in ['submitted', 'checked']:
                raise ValidationError("You can only reject a request in the 'Submitted' or 'Checked' state.")
            return {
                'name': 'Reject Per-Diem Request',
                'type': 'ir.actions.act_window',
                'res_model': 'wizard.per.diem.reject.request',
                'view_mode': 'form',
                'view_type': 'form',
                'target': 'new',
                'context': {'default_rejection_reason': record.rejection_reason},
            }

class PerDiemRequestLine(models.Model):
    _name = 'per.diem.request.line'
    _description = 'Per-Diem Request Line'

    request_id = fields.Many2one('per.diem.request', string='Per-Diem Request', ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    days = fields.Integer(string='Days on Duty', required=True, related='request_id.total_requested_days', readonly=True)
    daily_rate = fields.Float(string='Daily Per-Diem Rate', compute="_compute_daily_rate", store=True)
    total_cost = fields.Float(string='Total Per-Diem Cost', compute='_compute_total_cost', store=True)
    start_date = fields.Date(string='Start Date', related='request_id.start_date', store=True, readonly=True)
    end_date = fields.Date(string='End Date', related='request_id.end_date', store=True, readonly=True)

    @api.depends('employee_id')
    def _compute_daily_rate(self):
        for record in self:
            contract = record.employee_id.contract_id
            wage = contract.wage if contract else 0
            record.daily_rate = 0.0
            if wage:
                rate_record = self.env['per.diem.payment.rate'].search([
                    ('starting_range', '<=', wage),
                    ('ending_range', '>=', wage),
                ], limit=1)
                if rate_record:
                    record.daily_rate = rate_record.rate
                else:
                    raise ValidationError(
                        f"No per diem payment rate found for employee {record.employee_id.name} with wage {wage}."
                    )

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
                ('id', '!=', line.id),
                ('request_id.state', '=', 'approved')
            ])
            if overlapping_lines:
                raise ValidationError(
                    f"Employee {line.employee_id.name} already has an overlapping approved per-diem request."
                )