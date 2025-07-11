from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo import http
from odoo.http import request
from datetime import timedelta  # Import for deadline calculation

class RecruitmentRequest(models.Model):
    _name = 'hr.recruitments'
    _description = 'recruitment module main class'
    _order = 'create_date desc'

    name = fields.Char(string='Request name', required=True)
    number_of_recruits = fields.Integer(string='Number of Recruits', required=True)
    job_position_id = fields.Many2one('hr.job', string='Job Position', required=True)
    job_description = fields.Text(string='Job Description', store=True, readonly=False)
    created_by = fields.Many2one('res.users', string='Created By', default=lambda self: self.env.user)
    department_id = fields.Many2one('hr.department', string='Department', compute='_compute_department', store=True)
    employment_type_id = fields.Many2one('hr.contract.type', string='Employment/Contract Type')
    recruitment_type = fields.Selection([
        ('promotion', 'Promotion'),
        ('transfer', 'transfer'),
        ('external', 'External'),
    ], string='Recruitment Type')
    comment_by_hr_director = fields.Text(string='Comment by HR Director')
    comment_by_dceo = fields.Text(string='Comment by DCEO')
    comment_by_ceo = fields.Text(string='Comment by CEO')
    documents = fields.Many2many('ir.attachment', string='Attachments',
                                 help="Attach documents related to this request session")
    state_by_hr_director = fields.Selection([
        ('approved', 'Approved'),
        ('refused', 'Refused'),
    ])
    state_by_dceo = fields.Selection([
        ('approved', 'Approved'),
        ('refused', 'Refused'),
    ])
    state_by_ceo = fields.Selection([
        ('approved', 'Approved'),
        ('refused', 'Refused'),
    ])
    combined_state = fields.Selection([
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('refused', 'Rejected'),
        
    ], string="Combined State", compute='_compute_combined_state')
    promotion_created = fields.Boolean(default=False, readonly=True)
    is_creator = fields.Boolean(compute='_check_is_creator', default=True)
    # New fields for deadline
    duration = fields.Integer(string='Deadline Duration (Days)', default=15, required=True,
                              help="Number of days after CEO approval for the deadline")
    deadline = fields.Date(string='Deadline', readonly=True,
                           help="Deadline for the recruitment, set after CEO approval")
    ceo_approved_date = fields.Datetime(string='CEO Approved Date', readonly=True)
    refusal_reason_by_hr_director = fields.Text(string='Refusal Reason by HR Director')
    refusal_reason_by_dceo = fields.Text(string='Refusal Reason by DCEO')
    refusal_reason_by_ceo = fields.Text(string='Refusal Reason by CEO')
    # Check if it is creator
    def _check_is_creator(self):
        for record in self:
            record.is_creator = record.created_by.id == self.env.user.id
    # Model-level constraint for duration
    @api.constrains('duration')
    def _check_duration(self):
        for record in self:
            if record.duration <= 0:
                raise ValidationError(_("Deadline duration must be greater than zero."))

    # Add notification function
    @api.model
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })
    # Make Attachments Public in order to be accessible, by setting the public field to True
    @api.model_create_multi
    def create(self, vals_list):
        records = super(RecruitmentRequest, self).create(vals_list)
        for record in records:
            # Make documents public
            if record.documents:
                record.documents.write({'public': True})
            
            # Send notification to HR Director
            hr_directors = self.env.ref("user_group.group_hr_director").users
            title = "Recruitment Requested"
            message = f"A new recruitment request '{record.name}' has been created."
            for user in hr_directors:
                self.send_notification(message, user, title, model=self._name, res_id=record.id)
                # user.notify_success(title=title, message=message)
        
        return records


    def write(self, vals):
        res = super(RecruitmentRequest, self).write(vals)
        if 'documents' in vals:
            self.documents.write({'public': True})
        return res

    @api.depends('state_by_hr_director', 'state_by_dceo', 'state_by_ceo')
    def _compute_combined_state(self):
        for record in self:
            if 'refused' in [record.state_by_hr_director, record.state_by_dceo, record.state_by_ceo]:
                record.combined_state = 'refused'
            elif all(state == 'approved' for state in [record.state_by_hr_director, record.state_by_dceo, record.state_by_ceo]):
                record.combined_state = 'approved'
                record._create_or_update_job_position()
                if record.recruitment_type == 'promotion':
                    record._create_promotion()
            else:
                record.combined_state = 'pending'

    @api.depends('created_by')
    def _compute_department(self):
        for record in self:
            employee = self.env['hr.employee'].search([('user_id', '=', record.created_by.id)], limit=1)
            record.department_id = employee.department_id if employee else False

    def action_approve_hr_director(self):
        return self._open_approval_wizard('hr_director')
            # dceo = self.env.ref("user_group.group_admin_dceo").users
            # title = "Recruitment Request Approved"
            # message = f"Recruitment Request has been approved by the HR Director."
            # for user in dceo:
            #     self.send_notification(message, user, title, model=self._name, res_id=self.id)
            #     user.notify_success(title=title, message=message)
            # self.env.user.notify_success("Request Submitted")

    
    def action_reject_hr_director(self):
        return self._open_rejection_wizard('hr_director')

    def action_approve_dceo(self):
        return self._open_approval_wizard('dceo')
            # ceo = self.env.ref("user_group.group_ceo").users
            # title = "Recruitment Request Approved"
            # message = f"Recruitment Request has been approved by the dceo."
            # for user in ceo:
            #     self.send_notification(message, user, title, model=self._name, res_id=self.id)
            #     user.notify_success(title=title, message=message)
            # self.env.user.notify_success("Request Submitted")
    def _open_approval_wizard(self, approver):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Provide Approval Comment',
            'res_model': 'recruitment.approval.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id, 'approver': approver},
        }
    def action_reject_dceo(self):
        return self._open_rejection_wizard('dceo')

    def action_approve_ceo(self):
        for record in self:
            if record.duration <= 0:
                raise ValidationError(_("Deadline duration must be greater than zero."))
            approval_date = fields.Datetime.now()
            deadline_date = (approval_date + timedelta(days=record.duration)).date()
            record.write({
                'state_by_ceo': 'approved',
                'ceo_approved_date': approval_date,
                'deadline': deadline_date,
            })
            # title = "Recruitment Request Approved"
            # message = f"Recruitment Request has been approved by the CEO. Deadline set to {deadline_date}."
            # self.send_notification(message, record.created_by, title, model=self._name, res_id=record.id)
            # record.created_by.notify_success(title=title, message=message)

    def action_reject_ceo(self):
        return self._open_rejection_wizard('ceo')
    
    def _open_rejection_wizard(self, approver):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Provide Refusal Reason',
            'res_model': 'recruitment.rejection.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id, 'approver': approver},
        }

    def _create_or_update_job_position(self):
        """Create or update an hr.job record when the recruitment request is approved."""
        job_position = self.env['hr.job'].search([('id', '=', self.job_position_id.id)], limit=1)
        if job_position:
            job_position.write({
                'expected_employees': job_position.expected_employees + self.number_of_recruits,
                'no_of_recruitment': self.number_of_recruits,
                'department_id': self.department_id.id,
                'description': self.job_description,
                
            })
        else:
            self.env['hr.job'].create({
                'name': self.name,
                'expected_employees': self.number_of_recruits,
                'no_of_recruitment': self.number_of_recruits,
                'department_id': self.department_id.id,
                'employment_type_id': self.employment_type_id.id,
                'description': self.job_description,
            })

    def update_job_description(self):
        """This method updates the job description in the recruitment request."""
        if self.job_position_id:
            self.job_description = self.job_position_id.description

    def _create_promotion(self):
        """Automatically create a promotion in the promotion.approved model."""
        requested_by = self.created_by.name
        number_of_recruits = self.number_of_recruits
        if not self.promotion_created:
            self.env['promotion.approved'].create({
                'request_name': self.name,
                'related_recruitment_id': self.id,
                'requested_by': requested_by,
                'state': 'pending',
                'job_position_id': self.job_position_id.id,
                'number_of_recruits': number_of_recruits,
                'description': "Auto-registered promotion upon CEO approval.",
            })
            self.promotion_created = True