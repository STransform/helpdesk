from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import logging
_logger = logging.getLogger(__name__)

class ApplicantSummaryWizard(models.TransientModel):
    _name = 'hr.applicant.summary.wizard'
    _description = 'Wizard to Add Applicants to Summary'

    summary_id = fields.Many2one('hr.applicant.summary', string="Summary Batch", required=True, domain="[('state', '=', 'draft')]")
    applicant_ids = fields.Many2many(
        'hr.applicant',
        string="Applicants",
        required=True,
        domain="[('stage_id.name', '=', 'CEO Approval')]"
    )

    @api.model
    def default_get(self, fields):
        res = super(ApplicantSummaryWizard, self).default_get(fields)
        if 'applicant_ids' in fields and self._context.get('active_ids'):
            applicant_ids = self.env['hr.applicant'].browse(self._context.get('active_ids')).filtered(
                lambda a: a.stage_id.name == 'CEO Approval'
            ).ids
            res['applicant_ids'] = [(6, 0, applicant_ids)]
        return res

    def action_add_to_summary(self):
        self.ensure_one()
        for applicant in self.applicant_ids:
            if applicant.stage_id.name != 'CEO Approval':
                raise ValidationError(_("Applicant %s is not in the 'CEO Approval' stage.") % applicant.partner_name)
        self.summary_id.write({'applicant_ids': [(4, applicant_id) for applicant_id in self.applicant_ids.ids]})
        for applicant in self.applicant_ids:
            applicant.write({'summary_id': self.summary_id.id})
        return {'type': 'ir.actions.act_window_close'}

class ApplicantDetailsWizard(models.TransientModel):
    _name = 'hr.applicant.details.wizard'
    _description = 'Wizard to View Applicant Details'

    applicant_id = fields.Many2one('hr.applicant', string="Applicant", required=True, readonly=True)
    partner_name = fields.Char(string="Name", readonly=True)
    job_id = fields.Many2one('hr.job', string="Job Position", readonly=True)
    first_interview_result = fields.Float(string="Exam Result", readonly=True)
    second_interview_result = fields.Float(string="Interview Result", readonly=True)
    total_result = fields.Float(string="Total Result", readonly=True)
    cgpa_requirement = fields.Float(string="CGPA", readonly=True)
    experience = fields.Float(string="Experience (Years)", readonly=True)
    status = fields.Selection(
        selection=[('pending', 'Pending'), ('passed', 'Passed'), ('failed', 'Failed')],
        string="Status",
        readonly=True
    )
    ceo_approval = fields.Selection(
        selection=[('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')],
        string="CEO Approval",
        readonly=True
    )
    approve_reason = fields.Text(string="Approval Reason", readonly=True)
    refuse_reason = fields.Text(string="Refusal Reason", readonly=True)
    minutes = fields.Many2many(
        'ir.attachment',
        relation='hr_applicant_details_wizard_minutes_rel',
        column1='wizard_id',
        column2='attachment_id',
        string="Minutes",
        readonly=True
    )
    medical_forensic_attachment_ids = fields.Many2many(
        'ir.attachment',
        relation='hr_applicant_details_wizard_medical_rel',
        column1='wizard_id',
        column2='attachment_id',
        string="Medical and Forensic Results",
        readonly=True
    )

    @api.model
    def default_get(self, fields):
        res = super(ApplicantDetailsWizard, self).default_get(fields)
        applicant_id = self._context.get('default_applicant_id') or self._context.get('active_id')
        _logger.info("ApplicantDetailsWizard default_get: applicant_id=%s, context=%s, fields=%s", 
                     applicant_id, self._context, fields)
        
        if applicant_id:
            applicant = self.env['hr.applicant'].sudo().browse(applicant_id)
            if not applicant.exists():
                _logger.error("Applicant with ID %s does not exist.", applicant_id)
                raise ValidationError(_("Selected applicant does not exist."))
            
            _logger.info("Applicant data: id=%s, partner_name=%s, job_id=%s, first_interview_result=%s, "
                         "second_interview_result=%s, total_result=%s, cgpa_requirement=%s, experience=%s, "
                         "status=%s, ceo_approval=%s, approve_reason=%s, refuse_reason=%s, minutes=%s, "
                         "medical_forensic_attachment_ids=%s",
                         applicant.id, applicant.partner_name, applicant.job_id.id if applicant.job_id else False,
                         applicant.first_interview_result, applicant.second_interview_result, applicant.total_result,
                         applicant.cgpa_requirement, applicant.experience, applicant.status, applicant.ceo_approval,
                         applicant.approve_reason, applicant.refuse_reason, applicant.minutes.ids,
                         applicant.medical_forensic_attachment_ids.ids)
            
            res['applicant_id'] = applicant_id
            if 'partner_name' in fields:
                res['partner_name'] = applicant.partner_name or ''
            if 'job_id' in fields:
                res['job_id'] = applicant.job_id.id if applicant.job_id else False
            if 'first_interview_result' in fields:
                res['first_interview_result'] = applicant.first_interview_result or 0.0
            if 'second_interview_result' in fields:
                res['second_interview_result'] = applicant.second_interview_result or 0.0
            if 'total_result' in fields:
                res['total_result'] = applicant.total_result or 0.0
            if 'cgpa_requirement' in fields:
                res['cgpa_requirement'] = applicant.cgpa_requirement or 0.0
            if 'experience' in fields:
                res['experience'] = applicant.experience or 0.0
            if 'status' in fields:
                res['status'] = applicant.status or 'pending'
            if 'ceo_approval' in fields:
                res['ceo_approval'] = applicant.ceo_approval or 'pending'
            if 'approve_reason' in fields:
                res['approve_reason'] = applicant.approve_reason or ''
            if 'refuse_reason' in fields:
                res['refuse_reason'] = applicant.refuse_reason or ''
            if 'minutes' in fields:
                res['minutes'] = [(6, 0, applicant.minutes.ids)] if applicant.minutes else [(6, 0, [])]
            if 'medical_forensic_attachment_ids' in fields:
                res['medical_forensic_attachment_ids'] = [(6, 0, applicant.medical_forensic_attachment_ids.ids)] if applicant.medical_forensic_attachment_ids else [(6, 0, [])]
            
            _logger.info("ApplicantDetailsWizard default_get result: %s", res)
        
        return res

    @api.onchange('applicant_id')
    def _onchange_applicant_id(self):
        if self.applicant_id:
            _logger.info("ApplicantDetailsWizard onchange_applicant_id: applicant_id=%s, partner_name=%s", 
                         self.applicant_id.id, self.applicant_id.partner_name)
            values = {
                'partner_name': self.applicant_id.partner_name or '',
                'job_id': self.applicant_id.job_id.id if self.applicant_id.job_id else False,
                'first_interview_result': self.applicant_id.first_interview_result or 0.0,
                'second_interview_result': self.applicant_id.second_interview_result or 0.0,
                'total_result': self.applicant_id.total_result or 0.0,
                'cgpa_requirement': self.applicant_id.cgpa_requirement or 0.0,
                'experience': self.applicant_id.experience or 0.0,
                'status': self.applicant_id.status or 'pending',
                'ceo_approval': self.applicant_id.ceo_approval or 'pending',
                'approve_reason': self.applicant_id.approve_reason or '',
                'refuse_reason': self.applicant_id.refuse_reason or '',
                'minutes': [(6, 0, self.applicant_id.minutes.ids)] if self.applicant_id.minutes else [(6, 0, [])],
                'medical_forensic_attachment_ids': [(6, 0, self.applicant_id.medical_forensic_attachment_ids.ids)] if self.applicant_id.medical_forensic_attachment_ids else [(6, 0, [])],
            }
            _logger.info("ApplicantDetailsWizard onchange_applicant_id values: %s", values)
            return {'value': values}