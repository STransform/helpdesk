# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from random import randint
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError

import logging
from lxml import etree


class RecruitmentStage(models.Model):
    _name = "hr.recruitment.stage"
    _description = "Recruitment Stages"
    _order = 'sequence'

    name = fields.Char("Stage Name", required=True, translate=True)
    sequence = fields.Integer(
        "Sequence", default=10)
    job_ids = fields.Many2many(
        'hr.job', string='Job Specific',
        help='Specific jobs that use this stage. Other jobs will not use this stage.')
    requirements = fields.Text("Requirements")
    template_id = fields.Many2one(
        'mail.template', "Email Template",
        help="If set, a message is posted on the applicant using the template when the applicant is set to the stage.")
    fold = fields.Boolean(
        "Folded in Kanban",
        help="This stage is folded in the kanban view when there are no records in that stage to display.")
    hired_stage = fields.Boolean('Hired Stage',
        help="If checked, this stage is used to determine the hire date of an applicant")
    legend_blocked = fields.Char(
        'Red Kanban Label', default=lambda self: _('Blocked'), translate=True, required=True)
    legend_done = fields.Char(
        'Green Kanban Label', default=lambda self: _('Ready for Next Stage'), translate=True, required=True)
    legend_normal = fields.Char(
        'Grey Kanban Label', default=lambda self: _('In Progress'), translate=True, required=True)
    is_warning_visible = fields.Boolean(compute='_compute_is_warning_visible')

    @api.model
    def default_get(self, fields):
        if self._context and self._context.get('default_job_id') and not self._context.get('hr_recruitment_stage_mono', False):
            context = dict(self._context)
            context.pop('default_job_id')
            self = self.with_context(context)
        return super(RecruitmentStage, self).default_get(fields)

    @api.depends('hired_stage')
    def _compute_is_warning_visible(self):
        applicant_data = self.env['hr.applicant']._read_group([('stage_id', 'in', self.ids)], ['stage_id'], ['__count'])
        applicants = {stage.id: count for stage, count in applicant_data}
        for stage in self:
            if stage._origin.hired_stage and not stage.hired_stage and applicants.get(stage._origin.id):
                stage.is_warning_visible = True
            else:
                stage.is_warning_visible = False

#this class is added for external recruitment 
class HrRecruitmentStage(models.Model):
    _inherit = 'hr.recruitment.stage'

    cgpa_requirement = fields.Float(string="Minimum CGPA")
    minimum_experience = fields.Float(string="Minimum Experience", help="Minimum years of experience ")
   
    

class HrApplicant(models.Model):
    _inherit = 'hr.applicant'

    approve_reason = fields.Text(string="Approve Reason", readonly=True)
    refuse_reason = fields.Text(string="Refuse Reason", readonly=True)
    CEO_APPROVAL_STATUS = [
        ('draft', 'Draft'),
        ('pending', 'Pending'),
        ('submitted', 'Submitted'),  # New state
        ('approve', 'Approved'),
        ('refuse', 'Refused'),
    ]
    
    ceo_approval_status = fields.Selection(
        selection=CEO_APPROVAL_STATUS,
        string='CEO Approval',
        default='draft',
    )
    
    first_interview_result = fields.Float(
        string="Exam Result",
        help="Score or rating from the first interview."
    )
    second_interview_result = fields.Float(
        string="Interview Result",
        help="Score or rating from the second interview."
    )
    total_result = fields.Float(
        string="Total",
        compute="_compute_total_result",
        store=True,
        help="Total score of first and second interview results out of 100%."
    )
    pass_mark = fields.Float(
        string="Pass Mark",
        help="Minimum score required to pass the interview stage."
    )
    status = fields.Selection(
        selection=[
            ('pending', 'Pending'),
            ('passed', 'Passed'),
            ('failed', 'Failed'),
        ],
        string="Status",
        compute="_compute_status",
        store=True,
        readonly=True,
        default='pending',
        help="Status based on total result and pass mark."
    )
    medical_forensic_attachment_ids = fields.Many2many(
        'ir.attachment',
        relation='hr_applicant_medical_forensic_attachment_rel',
        column1='applicant_id',
        column2='attachment_id',
        required=True,
        string='Medical and Forensic Results',
        help="Attachments for medical and forensic results, mandatory in the Medical and Forensic stage."
    )
    is_first_interview_stage = fields.Boolean(
        string="Is Exam Stage",
        compute="_compute_stage_flags",
        store=True
    )
    is_second_interview_stage = fields.Boolean(
        string="Is Interview Stage",
        compute="_compute_stage_flags",
        store=True
    )
    is_medical_forensic_stage = fields.Boolean(
        string="Is Medical and Forensic Stage",
        compute="_compute_stage_flags",
        store=True,
        help="Indicates if the applicant is in the Medical and Forensic stage."
    )
    is_restricted_stage = fields.Boolean(
        string="Is Restricted Stage",
        compute="_compute_is_restricted_stage",
        store=True
    )
    minutes = fields.Many2many(
        'ir.attachment',
        string='Minutes',
        required=True,
        help="Attach meeting minutes or related documents."
    )
    is_ceo = fields.Boolean(string="Is CEO", compute="_compute_is_ceo", store=False)
    is_committee_user = fields.Boolean(
        string="Is Committee User",
        compute="_compute_is_committee_user",
        store=False
    )
    cgpa_requirement = fields.Float(
        string="CGPA",
        digits=(3, 2),
    )
    
    experience = fields.Float(string="Experience", store=True)
    is_hired_stage = fields.Boolean(string="Is Hired Stage", compute="_compute_is_hired_stage")
    can_reset_to_draft = fields.Boolean(
        string="Can Reset to Draft",
        compute="_compute_can_reset_to_draft",
        store=False,
        help="Indicates if the 'Reset to draft' button should be visible to the current user."
    )
    
    summary_id = fields.Many2one('hr.applicant.summary', string="Summary Batch", tracking=True)
    ceo_approval = fields.Selection([
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], default='pending', string="CEO Approval", tracking=True)
    ceo_approval_status = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending'),
        ('submitted', 'Submitted'),
        ('approve', 'Approved'),
        ('refuse', 'Refused')
    ], string="CEO Approval", tracking=True)
    def action_add_to_summary(self):
        """Add selected applicants to a summary batch."""
        if not self:
            raise ValidationError(_("No applicants selected."))
        ceo_approval_stage = self.env['hr.recruitment.stage'].search([('name', '=', 'CEO Approval')], limit=1)
        if not all(applicant.stage_id == ceo_approval_stage for applicant in self):
            raise ValidationError(_("Applicants must be in the 'CEO Approval' stage to be added to a summary."))

        return {
            'name': _('Add to Summary'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.applicant.summary.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_applicant_ids': self.ids},
        }
    

    @api.depends('ceo_approval_status', 'stage_id')
    def _compute_can_reset_to_draft(self):
        for applicant in self:
            if applicant.ceo_approval_status != 'refuse':
                applicant.can_reset_to_draft = False
                continue
            stage_name = applicant.stage_id.name if applicant.stage_id else False
            user = self.env.user
            is_committee = user.has_group('user_group.group_recruitment_commitee')
            is_director = user.has_group('user_group.group_hr_director')
            if (stage_name == 'Interview' and is_committee) or \
               (stage_name == 'Medical and Forensic' and is_director):
                applicant.can_reset_to_draft = True
            else:
                applicant.can_reset_to_draft = False

    def action_reset_to_draft(self):
        for applicant in self:
            if applicant.ceo_approval_status != 'refuse':
                raise ValidationError(
                    _("Can only reset to draft if the CEO approval status is 'Refused'.")
                )
            applicant.write({'ceo_approval_status': 'pending'})

    @api.depends('first_interview_result', 'second_interview_result')
    def _compute_total_result(self):
        for applicant in self:
            total = (applicant.first_interview_result or 0.0) + (applicant.second_interview_result or 0.0)
            if total > 100:
                raise ValidationError(
                    _("Total result cannot exceed 100 for applicant %s. Please adjust the exam or interview results.") 
                  
                )
            applicant.total_result = total

    @api.constrains('first_interview_result', 'second_interview_result', 'total_result')
    def _check_total_result(self):
        for applicant in self:
            if applicant.total_result > 100:
                raise ValidationError(_("Total result cannot exceed 100. Please adjust the exam or interview results."))

    @api.depends('total_result', 'pass_mark')
    def _compute_status(self):
        for applicant in self:
            if applicant.pass_mark and applicant.total_result >= applicant.pass_mark:
                applicant.status = 'passed'
            elif applicant.pass_mark and applicant.total_result < applicant.pass_mark:
                applicant.status = 'failed'
            else:
                applicant.status = 'pending'

    @api.depends('stage_id')
    def _compute_is_hired_stage(self):
        for applicant in self:
            applicant.is_hired_stage = applicant.stage_id.name == 'Hired stage'

    @api.depends('stage_id')
    def _compute_is_restricted_stage(self):
        restricted_stages = ['First Interview', 'Second Interview']
        for applicant in self:
            applicant.is_restricted_stage = applicant.stage_id.name in restricted_stages

    def _compute_is_ceo(self):
        for record in self:
            record.is_ceo = self.env.user.has_group("user_group.group_ceo")

    @api.depends('stage_id')
    def _compute_is_committee_user(self):
        committee_group = self.env.ref('user_group.group_recruitment_commitee', raise_if_not_found=False)
        for applicant in self:
            applicant.is_committee_user = bool(committee_group and self.env.user in committee_group.users)

    @api.depends('stage_id')
    def _compute_stage_flags(self):
        for applicant in self:
            stage_name = applicant.stage_id.name if applicant.stage_id else False
            applicant.is_first_interview_stage = stage_name in ['Exam', 'Hired stage', 'Interview', 'First Interview']
            applicant.is_second_interview_stage = stage_name in ['Interview', 'Hired stage', 'Second Interview']
            applicant.is_hired_stage = stage_name == 'Hired stage'
            applicant.is_medical_forensic_stage = stage_name == 'Medical and Forensic'



    @api.model
    def filter_applicants(self):
        initial_stage = self.env['hr.recruitment.stage'].search([('name', '=', 'Initial Qualification')], limit=1)
        if not initial_stage:
            return
        applicants = self.search([('stage_id', '=', initial_stage.id)])
        for applicant in applicants:
            if (applicant.cgpa_requirement < initial_stage.cgpa_requirement or
                applicant.experience < initial_stage.minimum_experience):
                rejected_stage = self.env['hr.recruitment.stage'].search([('name', '=', 'Rejected')], limit=1)
                if rejected_stage:
                    applicant.stage_id = rejected_stage.id

    @api.model
    def create(self, vals):
        # Set default CEO approval status
        if 'ceo_approval_status' not in vals:
            vals['ceo_approval_status'] = 'pending'

        # Stage restriction
        if 'stage_id' in vals:
            stage = self.env['hr.recruitment.stage'].browse(vals['stage_id'])
            if stage.name in ['Exam', 'Interview']:
                if not self.env.user.has_group('user_group.group_recruitment_commitee'):
                    raise ValidationError(_("You do not have permission to access this stage."))

        # CGPA validation
        job_id = vals.get('job_id')
        applicant_cgpa = vals.get('cgpa_requirement', 0.0)
        if job_id:
            job = self.env['hr.job'].sudo().browse(job_id)
            if not job.exists():
                raise ValidationError(_("The specified job position does not exist."))
            if job.cgpa_requirement > 0:
                if not isinstance(applicant_cgpa, (int, float)):
                    raise ValidationError(_("CGPA must be a numeric value."))
                if applicant_cgpa < 0.0 or applicant_cgpa > 4.0:
                    raise ValidationError(_("CGPA must be between 0.0 and 4.0."))
                if applicant_cgpa < job.cgpa_requirement:
                    raise ValidationError(
                        _("Your CGPA (%.2f) does not meet the minimum requirement of %.2f for the position '%s'.") % 
                        (applicant_cgpa, job.cgpa_requirement, job.name)
                    )

        return super(HrApplicant, self).create(vals)

    @api.model
    def send_notification(self, message, user, title, model, res_id, action_id=None):
        vals = {
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        }
        if action_id:
            vals['action_id'] = action_id
        self.env['custom.notification'].create(vals)

    def action_submit(self):
        """Submit the applicant results for CEO approval."""
        for applicant in self:
            if applicant.stage_id.name != 'Interview':
                raise ValidationError(_("Results can only be submitted in the Interview stage."))
            if not applicant.second_interview_result or not applicant.pass_mark or not applicant.minutes:
                raise ValidationError(_("Interview result, pass mark, and minutes are required before submission."))
            if applicant.ceo_approval_status in ['submitted', 'approve', 'refuse']:
                raise ValidationError(_("Results have already been submitted or processed."))

            applicant.write({'ceo_approval_status': 'submitted'})

            # Notify CEO
            ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
            action_id = self.env.ref('hr_recruitment.crm_case_categ0_act_job', raise_if_not_found=False)
            if ceo_group and ceo_group.users:
                title = "Results Submitted for Review"
                message = "Interview results for applicant have been submitted for your review."
                for user in ceo_group.users:
                    if user:
                        self.send_notification(
                            message=message,
                            user=user,
                            title=title,
                            model=self._name,
                            res_id=applicant.id,
                            action_id=action_id.id if action_id else False
                        )
                        # user.notify_info(message=message, title=title)

    def write(self, vals):
        action_id = self.env.ref('hr_recruitment.crm_case_categ0_act_job', raise_if_not_found=False)
        old_stages = {applicant.id: applicant.stage_id.id for applicant in self}

        # Notify CEO if medical_forensic_attachment_ids is updated
        if 'medical_forensic_attachment_ids' in vals:
            ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)

        # Track old values for interview result, status, and minutes
        old_second_interview_result = {applicant.id: applicant.second_interview_result for applicant in self}
        old_status = {applicant.id: applicant.status for applicant in self}
        old_minutes = {applicant.id: applicant.minutes.ids for applicant in self}

        # Handle stage transitions and validations
        if 'stage_id' in vals:
            new_stage = self.env['hr.recruitment.stage'].browse(vals['stage_id'])
            interview_stage = self.env['hr.recruitment.stage'].search([('name', '=', 'Interview')], limit=1)
            ceo_approval_stage = self.env['hr.recruitment.stage'].search([('name', '=', 'CEO Approval')], limit=1)
            medical_forensic_stage = self.env['hr.recruitment.stage'].search([('name', '=', 'Medical and Forensic')], limit=1)
            initial_stage = self.env['hr.recruitment.stage'].search([('name', '=', 'Initial Qualification')], limit=1)

            if vals['stage_id'] == initial_stage.id:
                self.filter_applicants()

            hr_director_group = self.env.ref('user_group.group_hr_director', raise_if_not_found=False)
            is_hr_director = hr_director_group and self.env.user in hr_director_group.users

            for applicant in self:
                current_stage = applicant.stage_id

                # --- New Validation: Interview result required before moving to CEO Approval
                if current_stage and current_stage.id == interview_stage.id and new_stage.id == ceo_approval_stage.id:
                    if not applicant.second_interview_result:
                        raise ValidationError(_("You must fill the Interview Result before moving to CEO Approval stage."))
                    if applicant.status != 'passed':
                        raise ValidationError(_("Only applicants with 'Passed' status can move to 'CEO Approval' stage."))

                # CEO approval check before Medical & Forensic
                # if current_stage and current_stage.id == ceo_approval_stage.id and new_stage.id == medical_forensic_stage.id:
                #     if applicant.ceo_approval != 'approved':
                #         raise ValidationError(_("Only applicants with 'Approved' CEO approval can move to 'Medical and Forensic' stage."))

                # Prevent committee/CEO from hiring directly
                if applicant.ceo_approval_status == 'approve':
                    is_committee = self.env.user.has_group('user_group.group_recruitment_commitee')
                    is_ceo = self.env.user.has_group('user_group.group_ceo')
                    if new_stage.name == 'Hired stage' and is_committee:
                        raise ValidationError(_("The committee cannot hire this applicant!"))
                    if new_stage.name == 'Hired stage' and is_ceo:
                        raise ValidationError(_("Only HR Officer can do that!"))

                # Exam → Interview requires Exam Result
                if current_stage and current_stage.name == 'Exam' and new_stage.name == 'Interview':
                    if not applicant.first_interview_result:
                        raise ValidationError(_("You must fill the Exam Result before moving to the Interview stage."))

                # Interview → Medical and Forensic requires Passed + CEO approval + HR Director
                if current_stage and current_stage.name == 'Interview' and new_stage.name == 'Medical and Forensic':
                    if applicant.status != 'passed':
                        raise ValidationError(_("Only applicants with 'Passed' status can be moved to 'Medical and Forensic' stage."))
                    if applicant.ceo_approval_status != 'approve':
                        raise ValidationError(_("CEO approval is required before moving to 'Medical and Forensic'"))
                    if not is_hr_director:
                        raise AccessError(_("Only the HR Director can move the applicant to 'Medical and Forensic'"))

                # Medical and Forensic → Hired stage requires attachment + HR Director
                if current_stage and current_stage.name == 'Medical and Forensic' and new_stage.name == 'Hired stage':
                    if not applicant.medical_forensic_attachment_ids:
                        raise ValidationError(_("Medical and Forensic results attachment is required before moving to 'Hired stage'"))
                    if not is_hr_director:
                        raise AccessError(_("Only the HR Director can move the applicant to 'Hired stage'"))

                # Direct Interview → Hired stage is not allowed
                if current_stage and current_stage.name == 'Interview' and new_stage.name == 'Hired stage':
                    raise ValidationError(_("Applicants must pass through 'Medical and Forensic' stage before moving to 'Hired stage'"))

                # Stage access restriction
                if new_stage.name in ['Exam', 'Interview']:
                    if not self.env.user.has_group('user_group.group_recruitment_commitee'):
                        raise ValidationError(_("Only Committee member can do that."))

        # Perform the actual write
        res = super(HrApplicant, self).write(vals)

        # Notify CEO if interview result, status is passed, and minutes are filled
        for applicant in self:
            if applicant.stage_id.name == 'Interview' and applicant.is_committee_user:
                new_second_interview_result = applicant.second_interview_result
                new_status = applicant.status
                new_minutes = applicant.minutes.ids

                # Check if relevant fields were updated
                result_updated = new_second_interview_result != old_second_interview_result.get(applicant.id)
                status_updated = new_status != old_status.get(applicant.id)
                minutes_updated = new_minutes != old_minutes.get(applicant.id)

                if (result_updated or status_updated or minutes_updated) and \
                   new_second_interview_result and new_status == 'passed' and new_minutes:
                    ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
                    if ceo_group and ceo_group.users:
                        title = "Interview Results Ready for Review"
                        message = f"Interview results, status 'Passed', and minutes have been updated for applicant {applicant.partner_name}."
                        for user in ceo_group.users:
                            if user:
                                self.send_notification(
                                    message=message,
                                    user=user,
                                    title=title,
                                    model=self._name,
                                    res_id=applicant.id,
                                    action_id=action_id.id if action_id else False
                                )

        # Reset CEO approval status to pending if stage changed
        if 'stage_id' in vals:
            applicants_to_reset = self.filtered(lambda a: a.stage_id.id != old_stages[a.id])
            if applicants_to_reset:
                applicants_to_reset.write({'ceo_approval_status': 'pending'})

        return res

    def action_ceo_approve(self):
        ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
        if not ceo_group or self.env.user not in ceo_group.users:
            raise AccessError(_("You do not have the rights to approve this applicant."))

        title = "Applicant's result approved!"
        message = f"CEO has approved this applicant"
        hr_director_group = self.env.ref('user_group.group_hr_director', raise_if_not_found=False)
        action_id = self.env.ref('hr_recruitment.crm_case_categ0_act_job', raise_if_not_found=False)

        if hr_director_group:
            for user in hr_director_group.users:
                if user:
                    self.send_notification(
                        message=message,
                        user=user,
                        title=title,
                        model=self._name,
                        res_id=self.id,
                        action_id=action_id.id if action_id else False
                    )
                    # user.notify_warning(message=message, title=title)
                    if self.is_medical_forensic_stage:
                        medical_title = "Medical and Forensic Results Approved"
                        medical_message = f"CEO has approved the medical and forensic results for applicant"
                        self.send_notification(
                            message=medical_message,
                            user=user,
                            title=medical_title,
                            model=self._name,
                            res_id=self.id,
                            action_id=action_id.id if action_id else False
                        )
                        # user.notify_warning(message=medical_message, title=medical_title)

        return {
            'name': _('Approve Reason'),
            'type': 'ir.actions.act_window',
            'res_model': 'applicant.get.approve.reason',
            'view_mode': 'form',
            'view_id': self.env.ref('hr_recruitment.applicant_get_approve_reason_view_form').id,
            'target': 'new',
            'context': {'default_applicant_ids': [(6, 0, self.ids)]},
        }

    def action_ceo_refuse(self):
        ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
        if not ceo_group or self.env.user not in ceo_group.users:
            raise AccessError(_("You do not have the rights to refuse this applicant."))
        title = "Applicant's result rejected!"
        message = f"CEO has rejected this applicant:"
        
        hr_director_group = self.env.ref('user_group.group_hr_director', raise_if_not_found=False)
        action_id = self.env.ref('hr_recruitment.crm_case_categ0_act_job', raise_if_not_found=False)
        if hr_director_group:
            for user in hr_director_group.users:
                if user:
                    self.send_notification(
                        message=message,
                        user=user,
                        title=title,
                        model=self._name,
                        res_id=self.id,
                        action_id=action_id.id if action_id else False
                    )
                    # user.notify_warning(message=message, title=title)

        return {
            'name': _('Refuse Reason'),
            'type': 'ir.actions.act_window',
            'res_model': 'applicant.refuse.reason.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('hr_recruitment.applicant_get_refuse_reason_view_form').id,
            'target': 'new',
            'context': {'default_applicant_ids': [(6, 0, self.ids)]},
        }

    def action_download_minutes(self):
        pass

class ApplicantGetApproveReason(models.Model):
    _name = "applicant.get.approve.reason"
    _description = "Approve Reason for Applicants"

    approve_reason_id = fields.Many2one(
        'hr.applicant.approve.reason',
        string="Approve Reason",
        required=True,
        domain="[('active', '=', True)]"
    )
    custom_approve_reason = fields.Text(
        string="Custom Approve Reason",
        help="Enter a custom reason if none of the predefined reasons apply."
    )
    applicant_ids = fields.Many2many('hr.applicant', string="Applicants", readonly=True)

    def action_approve_reason_apply(self):
        for wizard in self:
            for applicant in wizard.applicant_ids:
                if applicant.ceo_approval_status == 'approve':
                    raise ValidationError(_("This applicant has already been approved."))
                reason = wizard.custom_approve_reason or wizard.approve_reason_id.name
                applicant.write({
                    'ceo_approval_status': 'approve',
                    'approve_reason': reason
                })
        return {'type': 'ir.actions.act_window_close'}

class ApplicantGetRefuseReason(models.Model):
    _name = "applicant.refuse.reason.wizard"
    _description = "Refuse Reason for Applicants"

    refuse_reason_id = fields.Many2one(
        'hr.applicant.refuse.reason',
        string="Refuse Reason",
        required=True,
        domain="[('active', '=', True)]"
    )
    custom_refuse_reason = fields.Text(
        string="Custom Refuse Reason",
        help="Enter a custom reason if none of the predefined reasons apply."
    )
    send_mail = fields.Boolean(
        string="Send Email",
        default=True,
        help="If checked, an email will be sent to the applicant using the selected template."
    )
    template_id = fields.Many2one(
        'mail.template',
        string='Email Template',
        domain="[('model', '=', 'hr.applicant')]"
    )
    applicant_ids = fields.Many2many('hr.applicant', string="Applicants", readonly=True)
    applicant_without_email = fields.Char(
        compute='_compute_applicant_without_email',
        string="Applicants Without Email",
        readonly=True
    )

    @api.depends('applicant_ids')
    def _compute_applicant_without_email(self):
        for wizard in self:
            applicants_without_email = wizard.applicant_ids.filtered(lambda a: not a.email_from)
            wizard.applicant_without_email = ", ".join(applicants_without_email.mapped('name')) if applicants_without_email else False

    def action_refuse_reason_apply(self):
        for wizard in self:
            for applicant in wizard.applicant_ids:
                reason = wizard.custom_refuse_reason or wizard.refuse_reason_id.name
                applicant.write({
                    'refuse_reason': reason,
                    'ceo_approval_status': 'refuse',
                })
                if wizard.send_mail and applicant.email_from:
                    template_id = wizard.template_id.id or wizard.refuse_reason_id.template_id.id
                    if template_id:
                        applicant.message_post_with_template(template_id)
        return {'type': 'ir.actions.act_window_close'}
class ApplicantCategory(models.Model):
    _name = "hr.applicant.category"
    _description = "Category of applicant"

    def _get_default_color(self):
        return randint(1, 11)

    name = fields.Char("Tag Name", required=True)
    color = fields.Integer(string='Color Index', default=_get_default_color)

    _sql_constraints = [
        ('name_uniq', 'unique (name)', "Tag name already exists !"),
    ]

class ApplicantRefuseReason(models.Model):
    _name = "hr.applicant.refuse.reason"
    _description = 'Refuse Reason of Applicant'

    name = fields.Char('Description', required=True, translate=True)
    template_id = fields.Many2one('mail.template', string='Email Template', domain="[('model', '=', 'hr.applicant')]")
    active = fields.Boolean('Active', default=True)

class ApplicantApproveReason(models.Model):
    _name = "hr.applicant.approve.reason"
    _description = "Approve Reason for Applicant"

    name = fields.Char('Description', required=True, translate=True)
    active = fields.Boolean('Active', default=True)

    _sql_constraints = [
        ('name_uniq', 'unique(name)', "Approve reason name already exists!")
    ]
