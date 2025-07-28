from odoo import models, fields, api, _
from odoo.exceptions import UserError

class HrEmployeeTransfer(models.Model):
    _name = 'hr.employee.transfer'
    _description = 'Employee-Initiated Transfer Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Reference', readonly=True, default=lambda self: _('New'))
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, default=lambda self: self.env.user.employee_id)
    current_department_id = fields.Many2one('hr.department', string='Current Department', default = lambda self:self.env.user.employee_id.department_id, store=True)
    requested_department_id = fields.Many2one('hr.department', string='Requested Department', required=True)
    current_job_id = fields.Many2one('hr.job', string='Current Job', default = lambda self:self.env.user.employee_id.job_id)
    requested_job_id = fields.Many2one('hr.job', string='Requested Job')
    reason = fields.Text(string='Reason for Transfer', required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('current_dept_review', 'Current Dept Review'),
        ('target_dept_review', 'Target Dept Review'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
    ], string='Status', default='draft', tracking=True)
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments')
    rejection_reason = fields.Text(string='Rejection Reason', readonly=True)

    is_current_manager = fields.Boolean(string='Is Current Manager', compute='_compute_is_current_manager', store=False)
    is_target_manager = fields.Boolean(string='Is Target Manager', compute='_compute_is_target_manager', store=False)
    
    @api.depends('employee_id.department_id.manager_id')
    def _compute_is_current_manager(self):
        for record in self:
            record.is_current_manager = record.employee_id.department_id.manager_id.user_id == self.env.user

    @api.depends('requested_department_id.manager_id')
    def _compute_is_target_manager(self):
        for record in self:
            record.is_target_manager = record.requested_department_id.manager_id.user_id == self.env.user

    # send notification model
    def send_notification(self, message, user, title, model,res_id):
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
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.employee.transfer') or _('New')
            if vals.get('attachment_ids'):
                for command in vals['attachment_ids']:
                    if isinstance(command, (list, tuple)) and command[0] == 4:
                        attachment_id = command[1]
                        attachment = self.env['ir.attachment'].browse(attachment_id)
                        if attachment.exists():
                            attachment.write({'public': True})
        return super(HrEmployeeTransfer, self).create(vals_list)

    
    def write(self, vals):
        if 'attachment_ids' in vals and isinstance(vals['attachment_ids'], list):
            for command in vals['attachment_ids']:
                if isinstance(command, (list, tuple)) and command[0] == 4 and isinstance(command[1], int):
                    # This is a "link to existing record" command
                    attachment_id = command[1]
                    attachment = self.env['ir.attachment'].browse(attachment_id)
                    if attachment.exists():
                        attachment.write({'public': True})
        return super(HrEmployeeTransfer, self).write(vals)


    def action_submit(self):
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_('Only draft requests can be submitted.'))
        if self.employee_id.user_id != self.env.user:
            raise UserError(_('Only the employee can submit the transfer request.'))
        if not self.employee_id.department_id.manager_id or not self.employee_id.department_id.manager_id.user_id:
            raise UserError(_("Your current Department Doesn't Have a Manager. Please Contact the Admistrator."))
        
        ## send notification to the current department manager
        self.send_notification(
            message=_(f"A transfer request has been submitted for approval by {self.employee_id.name}."),
            user=self.employee_id.department_id.manager_id.user_id,
            title=_("Transfer Request Submitted"),
            model=self._name,
            res_id=self.id
        )
        ## change state to submitted
        self.state = 'submitted'
        

    def action_current_dept_approve(self):
        self.ensure_one()
        if self.state != 'submitted':
            raise UserError(_('Only requests in Submitted state can be approved.'))
        if self.employee_id.department_id.manager_id.user_id != self.env.user:
            raise UserError(_('Only the current department head can approve the transfer request.'))

        if not self.requested_department_id.manager_id or not self.requested_department_id.manager_id.user_id:
            raise UserError(_("The requested department doesn't have a manager. Please contact the administrator."))
        
        ## send notification to the target department manager
        self.send_notification(
            message=_(f"The transfer request for {self.employee_id.name} has been approved by the current department head."),
            user=self.requested_department_id.manager_id.user_id,
            title=_("Transfer Request Approved"),
            model=self._name,
            res_id=self.id
        )
        ## change state to the current_dept_review
        self.state = 'current_dept_review'

    def action_target_dept_approve(self):
        self.ensure_one()
        if self.state != 'current_dept_review':
            raise UserError(_('Only requests in Current Department Review can be approved.'))
        if self.requested_department_id.manager_id.user_id != self.env.user:
            raise UserError(_('Only the target department head can approve the transfer request.'))
            
        ## get hr director and send notification
        hr_director = self.env.ref('user_group.group_hr_director').users
        for user in hr_director:
            self.send_notification(
                message=_(f"The transfer request for {self.employee_id.name} has been approved by the current department head."),
                user=user,
                title=_("Transfer Request Approved"),
                model=self._name,
                res_id=self.id
            )
            
        self.state = 'target_dept_review'

    def action_hr_confirm(self):
        self.ensure_one()
        if self.state != 'target_dept_review':
            raise UserError(_('Only requests in Target Department Review can be confirmed.'))
        if not self.env.user.has_group('user_group.group_hr_director'):
            raise UserError(_("only HR Director can confirm the Transfer."))
        self.state = 'completed'
        self.employee_id.write({
            'department_id': self.requested_department_id.id,
            'job_id': self.requested_job_id.id,
        })

    def action_reject(self):
        self.ensure_one()
        if self.state not in ['submitted', 'current_dept_review']:
            raise UserError(_('Only requests in review stages can be rejected.'))
        return {
            'name': _('Reject Transfer Request'),
            'type': 'ir.actions.act_window',
            'res_model': 'reject.reason.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_transfer_model': 'hr.employee.transfer', 'default_transfer_id': self.id},
        }