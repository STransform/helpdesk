from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.http import request
from datetime import timedelta

class RecruitmentRequest(models.Model):
    _name = 'hr.recruitments'
    _description = 'Recruitment Module Main Class'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(string='Request Name', required=True, tracking=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, readonly=True, tracking=True, default=lambda self: self._get_default_employee())
    department_id = fields.Many2one('hr.department', string='Department', compute='_compute_department', store=True, readonly=True)
    job_id = fields.Many2one('hr.job', string='Current Position', compute='_compute_job_id', store=True, readonly=True)
    job_position_id = fields.Many2one('hr.job', string='Job Position', required=True, domain="[('department_id', '=', department_id)]")
    number_of_recruits = fields.Integer(string='Number of Recruits', required=True)
    job_description = fields.Text(string='Job Description', store=True, readonly=False)
    cgpa_requirement = fields.Float(string='Minimum CGPA Requirement', digits=(3, 2), default=2.0,)
    created_by = fields.Many2one('res.users', string='Created By', default=lambda self: self.env.user)
    employment_type_id = fields.Many2one('hr.contract.type', string='Employment/Contract Type')
    recruitment_type = fields.Selection([
        ('promotion', 'Promotion'),
        ('transfer', 'Transfer'),
        ('external', 'External'),
    ], string='Recruitment Type')
    career_level = fields.Selection([
        ('junior_level', 'Junior Level '),
        ('middle_level', 'Middle Level'),
        ('senior_level', 'Senior Level'),
    ], string='Career Level', default='junior_level')
    comment_by_hr_director = fields.Text(string='Comment by HR Director')
    comment_by_dceo = fields.Text(string='Comment by DCEO')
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
    ], string="Combined State", compute='_compute_combined_state', tracking=True)
    promotion_created = fields.Boolean(default=False, readonly=True)
    is_creator = fields.Boolean(compute='_check_is_creator', default=True)
    duration = fields.Integer(string='Deadline Duration (Days)', help="Number of days for the deadline set by HR Director")
    deadline = fields.Date(string='Deadline', readonly=True, help="Deadline for the recruitment, set after CEO approval")
    ceo_approved_date = fields.Datetime(string='CEO Approved Date', readonly=True)
    refusal_reason_by_hr_director = fields.Text(string='Refusal Reason by HR Director')
    refusal_reason_by_dceo = fields.Text(string='Refusal Reason by DCEO')
    refusal_reason_by_ceo = fields.Text(string='Refusal Reason by CEO')

    @api.model
    def _get_default_employee(self):
        user = self.env.user
        employee = self.env['hr.employee'].search([('user_id', '=', user.id)], limit=1)
        return employee.id if employee else False

    def _check_is_creator(self):
        for record in self:
            record.is_creator = record.created_by.id == self.env.user.id

    @api.constrains('duration')
    def _check_duration(self):
        for record in self:
            if record.duration and record.duration <= 0:
                raise ValidationError(_("Deadline duration must be greater than zero."))

    @api.constrains('cgpa_requirement')
    def _check_cgpa_requirement(self):
        for record in self:
            if record.recruitment_type == 'external' and record.cgpa_requirement <= 0:
                raise ValidationError(_("For recruitment, a CGPA requirement greater than 0 must be specified."))
            if record.cgpa_requirement < 0 or record.cgpa_requirement > 4.0:
                raise ValidationError(_("CGPA requirement must be between 0.0 and 4.0."))

    @api.model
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
            if not vals.get('name'):
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.recruitments') or _('New')
        records = super(RecruitmentRequest, self).create(vals_list)
        for record in records:
            if record.documents:
                record.documents.write({'public': True})
            hr_directors = self.env.ref("user_group.group_hr_director").users
            title = "Recruitment Requested"
            message = f"A new recruitment request '{record.name}' has been created by {record.employee_id.name}."
            for user in hr_directors:
                self.send_notification(message, user, title, model=self._name, res_id=record.id)
        return records

    def write(self, vals):
        res = super(RecruitmentRequest, self).write(vals)
        if 'documents' in vals:
            self.documents.write({'public': True})
        return res

    @api.depends('state_by_hr_director', 'state_by_dceo', 'state_by_ceo')
    def _compute_combined_state(self):
        for record in self:
            if any(state == 'refused' for state in [
                record.state_by_hr_director,
                record.state_by_dceo,
                record.state_by_ceo
            ]):
                record.combined_state = 'refused'
            elif all(state == 'approved' for state in [
                record.state_by_hr_director,
                record.state_by_dceo,
                record.state_by_ceo
            ]):
                record.combined_state = 'approved'
            else:
                record.combined_state = 'pending'


    @api.depends('employee_id')
    def _compute_department(self):
        for record in self:
            record.department_id = record.employee_id.department_id if record.employee_id else False

    @api.depends('employee_id')
    def _compute_job_id(self):
        for record in self:
            record.job_id = record.employee_id.job_id if record.employee_id else False

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            self.department_id = self.employee_id.department_id.id
            self.job_id = self.employee_id.job_id.id
            self.created_by = self.employee_id.user_id.id if self.employee_id.user_id else False
            self.job_position_id = False
            self.number_of_recruits = 0
            self.employment_type_id = False
            self.cgpa_requirement = 0.0
        else:
            self.department_id = False
            self.job_id = False
            self.created_by = False
            self.job_position_id = False
            self.number_of_recruits = 0
            self.employment_type_id = False
            self.cgpa_requirement = 0.0
        return {
            'domain': {
                'job_position_id': [('department_id', '=', self.department_id.id)] if self.department_id else []
            }
        }

    @api.onchange('job_position_id')
    def _onchange_job_position_id(self):
        if self.job_position_id:
            self.job_description = self.job_position_id.description
            self.number_of_recruits = self.job_position_id.no_of_recruitment or 0
            self.employment_type_id = self.job_position_id.contract_type_id.id if self.job_position_id.contract_type_id else False
            self.cgpa_requirement = self.job_position_id.cgpa_requirement or 0.0  # Updated: Removed hasattr check
            self.career_level = self.job_position_id.career_level
        else:
            self.job_description = False
            self.number_of_recruits = 0
            self.employment_type_id = False
            self.cgpa_requirement = 0.0
            self.career_level = False 

    def action_approve_hr_director(self):
        return self._open_approval_wizard('hr_director')

    def action_reject_hr_director(self):
        return self._open_rejection_wizard('hr_director')

    def action_approve_dceo(self):
        return self._open_approval_wizard('dceo')

    def action_reject_dceo(self):
        return self._open_rejection_wizard('dceo')

    def action_approve_ceo(self):
        for record in self:
            if not record.duration or record.duration <= 0:
                raise ValidationError(_("Deadline duration must be set and greater than zero before CEO approval."))
            approval_date = fields.Datetime.now()
            deadline_date = (approval_date + timedelta(days=record.duration)).date()
            record.write({
                'state_by_ceo': 'approved',
                'ceo_approved_date': approval_date,
                'deadline': deadline_date,
            })
            # Check if all approvals are in place
            if all(state == 'approved' for state in [
                record.state_by_hr_director,
                record.state_by_dceo,
                record.state_by_ceo
            ]):
                record._create_or_update_job_position()
                if record.recruitment_type == 'promotion':
                    record._create_promotion()
            title = "Recruitment Request Approved"
            message = f"Recruitment Request has been approved by the CEO."
            record.send_notification(message, record.created_by, title, model=record._name, res_id=record.id)
    def action_reject_ceo(self):
        return self._open_rejection_wizard('ceo')

    def _open_approval_wizard(self, approver):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Provide Approval Comment',
            'res_model': 'recruitment.approval.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id, 'approver': approver},
        }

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
        job_position = self.env['hr.job'].search([('id', '=', self.job_position_id.id)], limit=1)
        if job_position:
            job_position.write({
                'expected_employees': job_position.expected_employees + self.number_of_recruits,
                'no_of_recruitment': self.number_of_recruits,
                'department_id': self.department_id.id,
                'description': self.job_description,
                'contract_type_id': self.employment_type_id.id if self.employment_type_id else False,
                'cgpa_requirement': self.cgpa_requirement,
                'career_level': self.career_level,
                'recruitment_request_id': self.id,
                'website_published': True,
            })
        else:
            job_position = self.env['hr.job'].create({
                'name': self.name,
                'expected_employees': self.number_of_recruits,
                'no_of_recruitment': self.number_of_recruits,
                'department_id': self.department_id.id,
                'contract_type_id': self.employment_type_id.id if self.employment_type_id else False,
                'description': self.job_description,
                'cgpa_requirement': self.cgpa_requirement,
                'career_level': self.career_level,
                'recruitment_request_id': self.id,
                'website_published': True,
            })
        return job_position

    def update_job_description(self):
        if self.job_position_id:
            self.job_description = self.job_position_id.description
            self.cgpa_requirement = self.job_position_id.cgpa_requirement or 0.0  # Updated: Removed hasattr check

    def _create_promotion(self):
        requested_by = self.created_by.name
        number_of_recruits = self.number_of_recruits
        if not self.promotion_created:
            self.env['promotion.approved'].create({
                'request_name': self.name,
                'related_recruitment_id': self.id,
                'requested_by': self.created_by.id,
                'state': 'pending',
                'job_position_id': self.job_position_id.id,
                'number_of_recruits': number_of_recruits,
                'description': "Auto-registered promotion upon CEO approval.",
            })
            self.promotion_created = True

        hr_directors = self.env.ref("user_group.group_hr_director").users
        title = "Promotion Created"
        message = f"A new promotion request '{self.name}' has been created by {requested_by}."
        for user in hr_directors:
            self.send_notification(message, user, title, model='promotion.approved', res_id=self.id)

    def get_website_description(self):
        self.ensure_one()
        description = self.job_description or ""
        if self.cgpa_requirement > 0:
            description += f"\n\n**Minimum CGPA Requirement**: {self.cgpa_requirement:.2f} or above"
        return description
