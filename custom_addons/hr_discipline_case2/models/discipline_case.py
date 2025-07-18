from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class DisciplineCase(models.Model):
    _name = 'employee.discipline.case'
    _description = 'Employee Discipline Case Management'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    # Core Fields
    name = fields.Char('Case Reference', required=True, copy=False, default=lambda self: self.env['ir.sequence'].next_by_code('discipline.case') or _('New'), tracking=True)
    accuser_id = fields.Many2one('res.users', string='Accuser', readonly=True, default=lambda self: self.env.user, tracking=True)
    accused_employee_id = fields.Many2one('res.users', string='Accused', required=True, tracking=True)
    case_description = fields.Text('Case Description', required=True, tracking=True)
    discipline_type = fields.Selection([
        ('misconduct', 'Misconduct'),
        ('poor_performance', 'Poor Performance'),
        ('violence', 'Violence'),
        ('harassment', 'Harassment'),
        ('theft', 'Theft'),
        ('other', 'Other')
    ], string='Discipline Type', required=True, default='misconduct', tracking=True)
    documents = fields.Many2many('ir.attachment', relation='employee_discipline_case_documents_rel', string='Attachments', help="Documents submitted by accuser")

    # HR Fields
    accused_response = fields.Text('Accused Response', help="Response filled by HR via wizard", tracking=True, readonly=True)
    comment_by_hr = fields.Text('Comment by HR Director', tracking=True)
    state_by_hr = fields.Selection([
        ('resolved', 'Resolved'),
        ('escalated', 'Escalated to Committee'),
    ], string='HR Decision', tracking=True)

    # Committee Fields
    penalty_type = fields.Selection([
        ('salary', 'Salary Deduction'),
        ('warning_oral', 'Oral Warning'),
        ('first_written_warning', '1st Written Warning'),
        ('second_written_warning', '2nd Written Warning'),
        ('third_written_warning', '3rd Written Warning'),
        ('dismiss', 'Dismissal'),
        ('demotion', 'Demotion'),
    ], string='Penalty Type', tracking=True)
    witness_by_accused = fields.Many2many('res.users', relation='employee_discipline_case_witness_rel', string='Witnesses', help="Witnesses selected by committee", tracking=True)
    documents_for_committee = fields.Many2many('ir.attachment', relation='employee_discipline_case_committee_documents_rel', string='Committee Documents', help="Documents added by committee")
    comment_by_committee = fields.Text('Comment by Committee', tracking=True)
    case_revision = fields.Text('Revision', help="Committee’s revision after rejection", tracking=True)
    state_by_committee = fields.Selection([
        ('escalated', 'Escalated to CEO'),
        ('reviewed', 'Reviewed Post-Rejection'),
    ], string='Committee Decision', tracking=True)

    # CEO Fields
    comment_by_ceo = fields.Text('Comment by CEO', tracking=True)
    reason_for_revision = fields.Text('Reason for Rejection', help="Reason for rejection by CEO", tracking=True)
    state_by_ceo = fields.Selection([
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], string='CEO Decision', tracking=True)

    # Computed Fields
    combined_state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted to HR'),
        ('resolved', 'Resolved by HR'),
        ('pending_committee', 'Escalated to Committee'),
        ('pending_ceo', 'Sent to CEO'),
        ('under_review', 'Returned to Committee'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], string='Status', compute='_compute_combined_state', store=True, tracking=True, default='draft')
    is_creator = fields.Boolean(compute='_compute_is_creator', store=False)
    is_hr = fields.Boolean(compute='_compute_is_hr', store=False)
    is_committee = fields.Boolean(compute='_compute_is_committee', store=False)
    is_ceo = fields.Boolean(compute='_compute_is_ceo', store=False)
    is_submitted = fields.Boolean('Is Submitted', default=False, tracking=True)

    # Compute Methods
    @api.depends('state_by_hr', 'state_by_committee', 'state_by_ceo', 'is_submitted')
    def _compute_combined_state(self):
        for record in self:
            _logger.debug(f"Computing state for case {record.name}: is_submitted={record.is_submitted}, state_by_hr={record.state_by_hr}")
            if not record.is_submitted:
                record.combined_state = 'draft'
            elif not record.state_by_hr:
                record.combined_state = 'submitted'
            elif record.state_by_hr == 'resolved':
                record.combined_state = 'resolved'
            elif record.state_by_hr == 'escalated':
                if not record.state_by_committee:
                    record.combined_state = 'pending_committee'
                elif record.state_by_committee == 'escalated':
                    if not record.state_by_ceo:
                        record.combined_state = 'pending_ceo'
                    elif record.state_by_ceo == 'approved':
                        record.combined_state = 'approved'
                    elif record.state_by_ceo == 'rejected':
                        record.combined_state = 'under_review'
                elif record.state_by_committee == 'reviewed':
                    if not record.state_by_ceo or record.state_by_ceo == 'rejected':
                        record.combined_state = 'pending_ceo'
                    elif record.state_by_ceo == 'approved':
                        record.combined_state = 'approved'

    @api.depends('accuser_id')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.accuser_id == self.env.user
            _logger.debug(f"User {self.env.user.name} is_creator={record.is_creator} for case {record.name}")

    @api.depends_context('uid')
    def _compute_is_hr(self):
        for record in self:
            record.is_hr = self.env.user.has_group('user_group.group_hr_director')
            _logger.debug(f"User {self.env.user.name} is_hr={record.is_hr} for case {record.name}")

    @api.depends_context('uid')
    def _compute_is_committee(self):
        for record in self:
            record.is_committee = self.env.user.has_group('user_group.group_discipline_committee')

    @api.depends_context('uid')
    def _compute_is_ceo(self):
        for record in self:
            record.is_ceo = self.env.user.has_group('user_group.group_ceo')

    # Constraints
    _sql_constraints = [
        ('unique_case_reference', 'unique(name)', 'The Case Reference must be unique.')
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name'):
                vals['name'] = self.env['ir.sequence'].next_by_code('discipline.case') or _('New')
            vals['combined_state'] = 'draft'
            vals['is_submitted'] = False
        records = super(DisciplineCase, self).create(vals_list)
        for record in records:
            _logger.debug(f"Created case {record.name} with state Draft by {record.accuser_id.name}")
            if record.documents:
                record.documents.write({'public': True})
            record.message_post(body=_("Case created by %s.") % record.accuser_id.name)
            hr_group = self.env.ref('user_group.group_hr_director', raise_if_not_found=False)
            if hr_group:
                message = f"A new discipline case '{record.name}' has been created by {record.accuser_id.name}."
                record.message_post(body=message, partner_ids=hr_group.users.mapped('partner_id').ids)
        return records

    def write(self, vals):
        res = super(DisciplineCase, self).write(vals)
        if 'documents' in vals or 'documents_for_committee' in vals:
            for record in self:
                if record.documents:
                    record.documents.write({'public': True})
                if record.documents_for_committee:
                    record.documents_for_committee.write({'public': True})
        return res

    # Action Methods
    def action_submit(self):
        if not self.is_creator:
            raise ValidationError(_("Only the case creator can submit it."))
        if self.combined_state != 'draft':
            raise ValidationError(_("Only draft cases can be submitted."))
        self.write({
            'combined_state': 'submitted',
            'is_submitted': True
        })
        _logger.debug(f"Case {self.name} submitted by {self.env.user.name}, state changed to Submitted to HR")
        self.message_post(body=_("Submitted to HR"))
        hr_group = self.env.ref('user_group.group_hr_director', raise_if_not_found=False)
        if hr_group:
            message = f"Discipline case '{self.name}' requires your review."
            self.message_post(body=message, partner_ids=hr_group.users.mapped('partner_id').ids)
        return True

    def action_resolve(self):
        return self._open_wizard('resolve')

    def action_escalate_to_committee(self):
        return self._open_wizard('escalate_to_committee')

    def action_escalate_to_ceo(self):
        return self._open_wizard('escalate_to_ceo')

    def action_review(self):
        return self._open_wizard('review')

    def action_approve(self):
        return self._open_wizard('approve')

    def action_reject(self):
        return self._open_wizard('reject')

    def _open_wizard(self, wizard_type):
        wizard_model_map = {
            'resolve': 'discipline.resolve.wizard',
            'escalate_to_committee': 'discipline.escalate.committee.wizard',
            'escalate_to_ceo': 'discipline.escalate.ceo.wizard',
            'review': 'discipline.review.wizard',
            'approve': 'discipline.approve.wizard',
            'reject': 'discipline.reject.wizard',
        }
        wizard_model = wizard_model_map[wizard_type]
        return {
            'type': 'ir.actions.act_window',
            'name': f'{wizard_type.replace("_", " ").title()} Discipline Case',
            'res_model': wizard_model,
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id, 'wizard_type': wizard_type},
        }

# Wizard Models
class DisciplineResolveWizard(models.TransientModel):
    _name = 'discipline.resolve.wizard'
    _description = 'Resolve Discipline Case Wizard'

    accused_response = fields.Text('Accused Response', required=True)
    comment = fields.Text('Comment')

    def action_confirm(self):
        case = self.env['employee.discipline.case'].browse(self._context.get('active_id'))
        if not case.is_hr:
            raise ValidationError(_("Only HR Directors can resolve cases."))
        if case.combined_state != 'submitted':
            raise ValidationError(_("Only submitted cases can be resolved."))
        case.write({
            'accused_response': self.accused_response,
            'comment_by_hr': self.comment,
            'state_by_hr': 'resolved',
        })
        _logger.debug(f"Case {case.name} resolved by {self.env.user.name}")
        case.message_post(body=_("Case resolved by HR: %s") % (self.comment or 'No comment provided'))
        message = f"Discipline case '{case.name}' has been resolved by HR."
        case.message_post(body=message, partner_ids=[case.accuser_id.partner_id.id, case.accused_employee_id.partner_id.id])
        return {'type': 'ir.actions.act_window_close'}

class DisciplineEscalateCommitteeWizard(models.TransientModel):
    _name = 'discipline.escalate.committee.wizard'
    _description = 'Escalate to Committee Wizard'

    accused_response = fields.Text('Accused Response', required=True)
    comment = fields.Text('Comment')

    def action_confirm(self):
        case = self.env['employee.discipline.case'].browse(self._context.get('active_id'))
        if not case.is_hr:
            raise ValidationError(_("Only HR Directors can escalate to the committee."))
        if case.combined_state != 'submitted':
            raise ValidationError(_("Only submitted cases can be escalated to the committee."))
        case.write({
            'accused_response': self.accused_response,
            'comment_by_hr': self.comment,
            'state_by_hr': 'escalated',
        })
        _logger.debug(f"Case {case.name} escalated to committee by {self.env.user.name}")
        case.message_post(body=_("Case escalated to committee: %s") % (self.comment or 'No comment provided'))
        committee_group = self.env.ref('user_group.group_discipline_committee', raise_if_not_found=False)
        if committee_group:
            message = f"Discipline case '{case.name}' escalated to committee for review."
            case.message_post(body=message, partner_ids=committee_group.users.mapped('partner_id').ids)
        return {'type': 'ir.actions.act_window_close'}

class DisciplineEscalateCEOWizard(models.TransientModel):
    _name = 'discipline.escalate.ceo.wizard'
    _description = 'Escalate to CEO Wizard'

    penalty_type = fields.Selection([
        ('salary', 'Salary Deduction'),
        ('warning_oral', 'Oral Warning'),
        ('first_written_warning', '1st Written Warning'),
        ('second_written_warning', '2nd Written Warning'),
        ('third_written_warning', '3rd Written Warning'),
        ('dismiss', 'Dismissal'),
        ('demotion', 'Demotion'),
    ], string='Penalty Type', required=True)
    witness_by_accused = fields.Many2many('res.users', relation='employee_discipline_case_witness_wizard_rel', string='Witnesses', required=True)
    documents_for_committee = fields.Many2many('ir.attachment', relation='employee_discipline_case_committee_documents_wizard_rel', string='Committee Documents')
    comment = fields.Text('Comment')

    def action_confirm(self):
        case = self.env['employee.discipline.case'].browse(self._context.get('active_id'))
        if not case.is_committee:
            raise ValidationError(_("Only committee members can escalate to CEO."))
        if case.combined_state != 'pending_committee':
            raise ValidationError(_("Only cases pending committee review can be escalated to CEO."))
        case.write({
            'penalty_type': self.penalty_type,
            'witness_by_accused': [(6, 0, self.witness_by_accused.ids)],
            'documents_for_committee': [(6, 0, self.documents_for_committee.ids)],
            'comment_by_committee': self.comment,
            'state_by_committee': 'escalated',
        })
        _logger.debug(f"Case {case.name} escalated to CEO by {self.env.user.name}")
        case.message_post(body=_("Case escalated to CEO: %s") % (self.comment or 'No comment provided'))
        ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
        if ceo_group:
            message = f"Discipline case '{case.name}' escalated to CEO for review."
            case.message_post(body=message, partner_ids=ceo_group.users.mapped('partner_id').ids)
        return {'type': 'ir.actions.act_window_close'}

class DisciplineReviewWizard(models.TransientModel):
    _name = 'discipline.review.wizard'
    _description = 'Review Discipline Case Wizard'

    case_revision = fields.Text('Revision', required=True)
    penalty_type = fields.Selection([
        ('salary', 'Salary Deduction'),
        ('warning_oral', 'Oral Warning'),
        ('first_written_warning', '1st Written Warning'),
        ('second_written_warning', '2nd Written Warning'),
        ('third_written_warning', '3rd Written Warning'),
        ('dismiss', 'Dismissal'),
        ('demotion', 'Demotion'),
    ], string='Penalty Type')
    witness_by_accused = fields.Many2many('res.users', relation='employee_discipline_case_witness_review_wizard_rel', string='Witnesses')
    documents_for_committee = fields.Many2many('ir.attachment', relation='employee_discipline_case_committee_documents_review_wizard_rel', string='Committee Documents')
    comment = fields.Text('Comment')

    def action_confirm(self):
        case = self.env['employee.discipline.case'].browse(self._context.get('active_id'))
        if not case.is_committee:
            raise ValidationError(_("Only committee members can review cases."))
        if case.combined_state != 'under_review':
            raise ValidationError(_("Only rejected cases can be reviewed by the committee."))
        case.write({
            'case_revision': self.case_revision,
            'penalty_type': self.penalty_type or case.penalty_type,
            'witness_by_accused': [(6, 0, self.witness_by_accused.ids)] if self.witness_by_accused else case.witness_by_accused,
            'documents_for_committee': [(6, 0, self.documents_for_committee.ids)] if self.documents_for_committee else case.documents_for_committee,
            'comment_by_committee': self.comment,
            'state_by_committee': 'reviewed',
        })
        _logger.debug(f"Case {case.name} reviewed by committee by {self.env.user.name}")
        case.message_post(body=_("Case reviewed by committee: %s") % (self.comment or 'No comment provided'))
        ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
        if ceo_group:
            message = f"Discipline case '{case.name}' reviewed and resubmitted to CEO."
            case.message_post(body=message, partner_ids=ceo_group.users.mapped('partner_id').ids)
        return {'type': 'ir.actions.act_window_close'}

class DisciplineApproveWizard(models.TransientModel):
    _name = 'discipline.approve.wizard'
    _description = 'Approve Discipline Case Wizard'

    comment = fields.Text('Comment')

    def action_confirm(self):
        case = self.env['employee.discipline.case'].browse(self._context.get('active_id'))
        if not case.is_ceo:
            raise ValidationError(_("Only the CEO can approve cases."))
        if case.combined_state not in ['pending_ceo']:
            raise ValidationError(_("Only cases pending CEO review can be approved."))
        case.write({
            'comment_by_ceo': self.comment,
            'state_by_ceo': 'approved',
        })
        _logger.debug(f"Case {case.name} approved by CEO {self.env.user.name}")
        case.message_post(body=_("Case approved by CEO: %s") % (self.comment or 'No comment provided'))
        message = f"Discipline case '{case.name}' has been approved by CEO."
        case.message_post(body=message, partner_ids=[case.accuser_id.partner_id.id, case.accused_employee_id.partner_id.id])
        return {'type': 'ir.actions.act_window_close'}

class DisciplineRejectWizard(models.TransientModel):
    _name = 'discipline.reject.wizard'
    _description = 'Reject Discipline Case Wizard'

    reason_for_revision = fields.Text('Reason for Rejection')
    comment = fields.Text('Comment',required=True)

    def action_confirm(self):
        case = self.env['employee.discipline.case'].browse(self._context.get('active_id'))
        if not case.is_ceo:
            raise ValidationError(_("Only the CEO can reject cases."))
        if case.combined_state not in ['pending_ceo']:
            raise ValidationError(_("Only cases pending CEO review can be rejected."))
        case.write({
            'reason_for_revision': self.reason_for_revision,
            'comment_by_ceo': self.comment,
            'state_by_ceo': 'rejected',
        })
        _logger.debug(f"Case {case.name} rejected by CEO {self.env.user.name}")
        case.message_post(body=_("Case rejected by CEO: %s") % (self.comment or 'No comment provided'))
        committee_group = self.env.ref('user_group.group_discipline_committee', raise_if_not_found=False)
        if committee_group:
            message = f"Discipline case '{case.name}' rejected by CEO with reason: {self.reason_for_revision}. Please review and resubmit."
            case.message_post(body=message, partner_ids=committee_group.users.mapped('partner_id').ids)
        return {'type': 'ir.actions.act_window_close'}