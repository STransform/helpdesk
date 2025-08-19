from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import logging
_logger = logging.getLogger(__name__)

class ApplicantSummary(models.Model):
    _name = 'hr.applicant.summary'
    _description = 'Applicant Summary for CEO Approval'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="Summary Name", required=True)
    applicant_ids = fields.Many2many(
        'hr.applicant',
        string="Applicants",
        domain="[('stage_id.name', '=', 'CEO Approval')]"
    )
    selected_applicant_id = fields.Many2one(
        'hr.applicant',
        string="Selected Applicant",
        help="Select an applicant to view details",
        domain="[('stage_id.name', '=', 'CEO Approval'), ('id', 'in', applicant_ids)]"
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], string='Status', default='draft')
    submitted_by = fields.Many2one('res.users', string="Submitted By", readonly=True)
    submitted_date = fields.Date(string="Submitted Date", readonly=True)
    company_id = fields.Many2one('res.company', string="Company")

    def _get_default_name(self):
        return self.env['ir.sequence'].next_by_code('hr.applicant.summary') or _('New')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == _('New'):
                vals['name'] = self._get_default_name()
        return super(ApplicantSummary, self).create(vals_list)

    @api.model
    def send_notification(self, message, user, title, model, res_id):
        """Send a notification to the specified user."""
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    def action_submit_summary(self):
        """Submit the summary to CEO and notify them."""
        self.ensure_one()
        if self.state != 'draft':
            raise ValidationError(_("Only summaries in 'Draft' state can be submitted."))
        if not self.applicant_ids:
            raise ValidationError(_("No applicants are linked to this summary."))

        self.write({
            'state': 'submitted',
            'submitted_by': self.env.user.id,
            'submitted_date': fields.Datetime.now()
        })

        # Notify CEO
        ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
        if ceo_group and ceo_group.users:
            title = f"New Applicant Summary Submitted: {self.name}"
            message = f"Applicant summary '{self.name}' has been submitted for your review by {self.env.user.name}."
            for user in ceo_group.users:
                if user:
                    self.send_notification(
                        message=message,
                        user=user,
                        title=title,
                        model=self._name,
                        res_id=self.id
                    )

    def action_approve_all(self):
        """Approve all applicants in the summary and notify recruitment committee."""
        self.ensure_one()
        if not self.env.user.has_group('user_group.group_ceo'):
            raise ValidationError(_("Only the CEO can approve the summary."))
        if self.state != 'submitted':
            raise ValidationError(_("Only submitted summaries can be approved."))

        medical_forensic_stage = self.env['hr.recruitment.stage'].search([('name', '=', 'Medical and Forensic')], limit=1)
        if not medical_forensic_stage:
            raise ValidationError(_("Medical and Forensic stage not found."))

        for applicant in self.applicant_ids:
            applicant.write({
                'ceo_approval': 'approved',
                'stage_id': medical_forensic_stage.id,
                'ceo_approval_status': 'approve'
            })

        self.write({'state': 'approved'})

        # Notify Recruitment Committee
        committee_group = self.env.ref('user_group.group_hr_director', raise_if_not_found=False)
        if committee_group and committee_group.users:
            title = f"Applicant Summary Approved: {self.name}"
            message = f"Applicant summary '{self.name}' has been approved by the CEO."
            for user in committee_group.users:
                if user:
                    self.send_notification(
                        message=message,
                        user=user,
                        title=title,
                        model=self._name,
                        res_id=self.id
                    )

    def action_reject_all(self):
        """Reject all applicants in the summary and notify recruitment committee."""
        self.ensure_one()
        if not self.env.user.has_group('user_group.group_ceo'):
            raise ValidationError(_("Only the CEO can reject the summary."))
        if self.state != 'submitted':
            raise ValidationError(_("Only submitted summaries can be rejected."))

        rejected_stage = self.env['hr.recruitment.stage'].search([('name', '=', 'Interview')], limit=1)
        if not rejected_stage:
            raise ValidationError(_("Rejected stage not found."))

        for applicant in self.applicant_ids:
            applicant.write({
                'ceo_approval': 'rejected',
                'stage_id': rejected_stage.id,
                'ceo_approval_status': 'refuse'
            })

        self.write({'state': 'rejected'})

        # Notify Recruitment Committee
        committee_group = self.env.ref('user_group.group_hr_director', raise_if_not_found=False)
        if committee_group and committee_group.users:
            title = f"Applicant Summary Rejected: {self.name}"
            message = f"Applicant summary '{self.name}' has been rejected by the CEO."
            for user in committee_group.users:
                if user:
                    self.send_notification(
                        message=message,
                        user=user,
                        title=title,
                        model=self._name,
                        res_id=self.id
                    )

    def action_view_applicants(self):
        """Smart button to view applicants in the summary."""
        self.ensure_one()
        return {
            'name': _('Applicants'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.applicant',
            'view_mode': 'kanban,tree,form',
            'domain': [('id', 'in', self.applicant_ids.ids)],
            'context': {'default_summary_id': self.id},
        }

    def action_view_applicant_details(self, applicant_id=None):
        """Open a wizard to view details of a selected applicant."""
        self.ensure_one()
        if not self.env.user.has_group('user_group.group_ceo'):
            raise ValidationError(_("Only the CEO can view applicant details."))

        applicant_id = applicant_id or self.selected_applicant_id.id or self.env.context.get('active_applicant_id')
        if not applicant_id:
            _logger.error("No applicant_id provided in action_view_applicant_details: context=%s", self._context)
            raise ValidationError(_("No applicant selected."))

        applicant = self.env['hr.applicant'].sudo().browse(applicant_id)
        if not applicant.exists():
            _logger.error("Applicant with ID %s does not exist.", applicant_id)
            raise ValidationError(_("Selected applicant does not exist."))

        _logger.info("Opening ApplicantDetailsWizard for applicant_id=%s, partner_name=%s",
                    applicant_id, applicant.partner_name)

        return {
            'name': _('Applicant Details'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.applicant.details.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('hr_recruitment.hr_applicant_details_wizard_form').id,
            'target': 'new',
            'context': {
                'default_applicant_id': applicant_id,
                'active_id': applicant_id,
                'active_model': 'hr.applicant',
            },
        }