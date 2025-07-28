from odoo import models, fields, api, _
from odoo.exceptions import UserError

class HrDepartmentTransfer(models.Model):
    _name = 'hr.department.transfer'
    _description = 'Department-Initiated Transfer Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Reference', readonly=True, default=lambda self: _('New'))
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    current_department_id = fields.Many2one('hr.department', string='Current Department', compute='_compute_requested_employee_info', store=True)
    current_job_id = fields.Many2one('hr.job', string='Current Job', compute='_compute_requested_employee_info', store=True)
    requested_job_id = fields.Many2one('hr.job', string='Requested Job')
    reason = fields.Text(string='Reason for Transfer', required=True)
    initiator_id = fields.Many2one('hr.employee', string='Initiator', required=True, default=lambda self: self.env.user.employee_id, readonly=True)
    requested_department_id = fields.Many2one('hr.department', string='Requested Department', default=lambda self: self.env.user.employee_id.department_id, required=True, readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('current_dept_review', 'Current Dept Review'),
        ('employee_review', 'Employee Review'),
        ('hr_review', 'HR Review'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
    ], string='Status', default='draft', tracking=True)
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments')
    rejection_reason = fields.Text(string='Rejection Reason', readonly=True)
    is_current_manager = fields.Boolean(string='Is Current Manager', compute='_compute_is_current_manager', store=False)
    is_target_manager = fields.Boolean(string='Is Target Manager', compute='_compute_is_target_manager', store=False)
    is_requested_employee = fields.Boolean(string='Is Requested Employee', compute='_compute_is_requested_employee', store=False)


    @api.depends('employee_id.department_id.manager_id')
    def _compute_is_current_manager(self):
        for record in self:
            record.is_current_manager = record.employee_id.department_id.manager_id.user_id == self.env.user

    @api.depends('requested_department_id.manager_id')
    def _compute_is_target_manager(self):
        for record in self:
            record.is_target_manager = record.requested_department_id.manager_id.user_id == self.env.user
    
    @api.constrains('employee_id')
    def _check_employee_department(self):
        for record in self:
            if not record.employee_id.user_id:
                raise UserError(_("The employee does not have a user account. Please contact the administrator."))
            if not record.employee_id.department_id:
                raise UserError(_("The employee's department is not set. Please contact the administrator."))
            if record.employee_id.department_id == record.requested_department_id:
                raise UserError(_("You cannot initiate a transfer request to the same department."))
    @api.depends('employee_id')
    def _compute_is_requested_employee(self):
        for record in self:
            record.is_requested_employee = record.employee_id.user_id == self.env.user
            if record.requested_department_id == record.employee_id.department_id:
                raise UserError(_("You cannot initiate a transfer request to the same department."))
            
            record.current_department_id = record.employee_id.department_id
            record.current_job_id = record.employee_id.job_id

    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.department.transfer') or _('New')
                
            if vals.get('attachment_ids'):
                vals['attachment_ids'] = [(6, 0, vals['attachment_ids'])]
        return super(HrDepartmentTransfer, self).create(vals_list)

    def write(self, vals):
        if 'attachment_ids' in vals:
            vals['attachment_ids'] = [(6, 0, vals['attachment_ids'])]
        return super(HrDepartmentTransfer, self).write(vals)

    def action_submit(self):
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_('Only draft requests can be submitted.'))
        if self.initiator_id.user_id != self.env.user:
            raise UserError(_('Only the initiator can submit the transfer request.'))
        if not self.employee_id.department_id.manager_id or not self.employee_id.department_id.manager_id.user_id:
            raise UserError(_("The current department doesn't have a manager. Please contact the administrator."))
        self.send_notification(
            message=_(f"A transfer request has been submitted for {self.employee_id.name} by {self.initiator_id.name}."),
            user=self.employee_id.department_id.manager_id.user_id,
            title=_("Transfer Request Submitted"),
            model=self._name,
            res_id=self.id
        )
        self.state = 'submitted'

    def action_current_dept_approve(self):
        self.ensure_one()
        if self.state != 'submitted':
            raise UserError(_('Only submitted requests can be approved.'))
        if self.employee_id.department_id.manager_id.user_id != self.env.user:
            raise UserError(_('Only the current department head can approve the transfer request.'))
        self.send_notification(
            message=_(f"The transfer request for {self.employee_id.name} has been approved by the current department head."),
            user=self.employee_id.user_id,
            title=_("Transfer Request Approved"),
            model=self._name,
            res_id=self.id
        )
        self.state = 'current_dept_review'

    def action_employee_approve(self):
        self.ensure_one()
        if self.state != 'current_dept_review':
            raise UserError(_('Only requests Reviewed BY Employee Department Manager can be approved.'))
        if self.employee_id.user_id != self.env.user:
            raise UserError(_('Only the employee can approve the transfer request.'))
        hr_director = self.env.ref('user_group.group_hr_director').users
        for user in hr_director:
            self.send_notification(
                message=_(f"The transfer request for {self.employee_id.name} has been approved by the employee."),
                user=user,
                title=_("Transfer Request Approved"),
                model=self._name,
                res_id=self.id
            )
        self.state = 'employee_review'

    def action_hr_confirm(self):
        self.ensure_one()
        if self.state != 'employee_review':
            raise UserError(_('Only requests Reviewed BY Employee can be confirmed.'))
        if not self.env.user.has_group('user_group.group_hr_director'):
            raise UserError(_('Only HR Director can confirm the transfer.'))
        self.state = 'completed'
        self.employee_id.write({
            'department_id': self.requested_department_id.id,
            'job_id': self.requested_job_id.id,
        })

    def action_reject(self):
        self.ensure_one()
        if self.state not in ['current_dept_review', 'submitted',]:
            raise UserError(_('Only requests in review stages can be rejected.'))
        return {
            'name': _('Reject Transfer Request'),
            'type': 'ir.actions.act_window',
            'res_model': 'reject.reason.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_transfer_model': 'hr.department.transfer', 'default_transfer_id': self.id},
        }