from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class EmployeeComplaint(models.Model):
    _name = 'employee.complaint'
    _description = 'Employee Complaint'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    # Fields
    name = fields.Char('Complaint reference', required=True, copy=False, default=lambda self: self.env['ir.sequence'].next_by_code('employee.complaint') or _('New'), tracking=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, tracking=True, default=lambda self: self._get_default_employee())
    issue_type = fields.Selection([
        ('rules', 'Rule Interpretation'),
        ('benefits', 'Benefit Utilization'),
        ('rights', 'Rights Violation'),
        ('environment', 'Work Environment'),
        ('promotion', 'Promotion'),
        ('position', 'Position Allocation'),
        ('evaluation', 'Evaluation'),
        ('other', 'Other')
    ], string='Complaint Type', required=True, tracking=True)
    description = fields.Text(string='Description', required=True, tracking=True)
    documents = fields.Many2many('ir.attachment', relation='employee_complaint_for_complainer_rel', string='Attachments', help="Documents submitted by the complainant")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('legal_reviewed', 'Committee Reviewed'),
        ('accept_legal_review', 'Accepted Committee Decision'),
        ('reject_legal_review', 'Escalated to CEO'),
        ('ceo_reviewed', 'CEO Reviewed'),
        ('accept_ceo_review', 'Accepted CEO Decision'),
        ('reject_ceo_review', 'Rejected CEO Decision')
    ], default='draft', string='Status', tracking=True)
    decision_by_legalservice = fields.Text(string='Committee Decision', readonly=True)
    decision_by_ceo = fields.Text(string='CEO Decision', readonly=True)
    created_on = fields.Datetime(string='Created On', default=fields.Datetime.now)
    documents_by_legal_service = fields.Many2many('ir.attachment', relation='employee_complaint_for_legal_service_rel', string='Documents by Committee', readonly=True)
    comment_accept_legal = fields.Text('Comment on Accept Committee Review', readonly=True)
    comment_reject_legal = fields.Text('Comment on Reject Committee Review', readonly=True)
    comment_accept_ceo = fields.Text('Comment on Accept CEO Review', readonly=True)
    comment_reject_ceo = fields.Text('Comment on Reject CEO Review', readonly=True)

    # Computed Fields
    is_creator = fields.Boolean(string="Is Creator", compute="_compute_is_creator", store=False)
    is_ceo = fields.Boolean(string="Is CEO", compute="_compute_is_ceo", store=False)
    is_legal_service = fields.Boolean(string="Is Committee", compute="_compute_is_legal_service", store=False)

    # SQL Constraints
    _sql_constraints = [
        ('unique_case_reference', 'unique(name)', 'The Case Reference must be unique.')
    ]

    # Computed Field Methods
    @api.depends('employee_id')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.employee_id.user_id == self.env.user

    def _compute_is_ceo(self):
        for record in self:
            record.is_ceo = self.env.user.has_group('user_group.group_ceo')

    def _compute_is_legal_service(self):
        for record in self:
            record.is_legal_service = self.env.user.has_group('user_group.group_complainer_committee')

    @api.model
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    # Default Employee Method
    @api.model
    def _get_default_employee(self):
        employee = self.env['hr.employee'].search([('user_id', '=', self.env.user.id)], limit=1)
        return employee or False

    # Create Method
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name'):
                vals['name'] = self.env['ir.sequence'].next_by_code('employee.complaint') or _('New')
        records = super().create(vals_list)
        for record in records:
            if record.documents:
                record.documents.write({
                    'res_model': self._name,
                    'res_id': record.id,
                    'public': True,
                })
        return records


    # Write Method
    def write(self, vals):
        if 'state' in vals:
            self._validate_state_transition(self.state, vals['state'])
        res = super().write(vals)
        if 'documents' in vals or 'documents_by_legal_service' in vals:
            for record in self:
                attachments = record.documents | record.documents_by_legal_service
                if attachments:
                    attachments.sudo().write({
                        'res_model': self._name,
                        'res_id': record.id,
                        'public': True
                    })
        return res

    # State Transition Validation
    def _validate_state_transition(self, current_state, new_state):
        transitions = {
            'draft': ['submitted'],
            'submitted': ['legal_reviewed'],
            'legal_reviewed': ['accept_legal_review', 'reject_legal_review'],
            'reject_legal_review': ['ceo_reviewed'],
            'ceo_reviewed': ['accept_ceo_review', 'reject_ceo_review']
        }
        if new_state not in transitions.get(current_state, []):
            raise ValidationError(_("Invalid state transition from '%s' to '%s'.") % (current_state, new_state))

    # Action Methods
    def action_submit(self):
        self.ensure_one()
        if self.state != 'draft':
            raise ValidationError(_("Only complaints in draft state can be submitted."))
        if not self.is_creator:
            raise ValidationError(_("Only the creator can submit the complaint."))
        return self._open_wizard('submit')

    def action_legal_review(self):
        self.ensure_one()
        if self.state != 'submitted':
            raise ValidationError(_("Only submitted complaints can be reviewed by committee."))
        if not self.is_legal_service:
            raise ValidationError(_("Only committee can review the complaint."))
        return self._open_wizard('legal_review')

    def action_accept_legal_review(self):
        self.ensure_one()
        if self.state != 'legal_reviewed':
            raise ValidationError(_("Only Committee reviewd complaints can be accepted."))
        if not self.is_creator:
            raise ValidationError(_("Only the creator can accept the committee review."))
        return self._open_wizard('accept_legal_review')

    def action_reject_legal_review(self):
        self.ensure_one()
        if self.state != 'legal_reviewed':
            raise ValidationError(_("Only Committee reviewedcomplaints can be rejected."))
        if not self.is_creator:
            raise ValidationError(_("Only the creator can reject the committee review."))
        return self._open_wizard('reject_legal_review')

    def action_ceo_review(self):
        self.ensure_one()
        if self.state != 'reject_legal_review':
            raise ValidationError(_("Only rejected committee reviews can be reviewed by CEO."))
        if not self.is_ceo:
            raise ValidationError(_("Only the CEO can review the complaint."))
        return self._open_wizard('ceo_review')

    def action_accept_ceo_review(self):
        self.ensure_one()
        if self.state != 'ceo_reviewed':
            raise ValidationError(_("Only CEO reviewed complaints can be accepted."))
        if not self.is_creator:
            raise ValidationError(_("Only the creator can accept the CEO review."))
        return self._open_wizard('accept_ceo_review')

    def action_reject_ceo_review(self):
        self.ensure_one()
        if self.state != 'ceo_reviewed':
            raise ValidationError(_("Only CEO reviewed complaints can be rejected."))
        if not self.is_creator:
            raise ValidationError(_("Only the creator can reject the CEO review."))
        return self._open_wizard('reject_ceo_review')

    def _open_wizard(self, wizard_type):
        wizard_model_map = {
            'submit': 'employee.complaint.submit.wizard',
            'legal_review': 'employee.complaint.legal.review.wizard',
            'accept_legal_review': 'employee.complaint.accept.legal.wizard',
            'reject_legal_review': 'employee.complaint.reject.legal.wizard',
            'ceo_review': 'employee.complaint.ceo.review.wizard',
            'accept_ceo_review': 'employee.complaint.accept.ceo.wizard',
            'reject_ceo_review': 'employee.complaint.reject.ceo.wizard',
        }
        wizard_model = wizard_model_map[wizard_type]
        return {
            'type': 'ir.actions.act_window',
            'name': f'{wizard_type.replace("_", " ").title()} Complaint',
            'res_model': wizard_model,
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id},
        }

# Wizard Models
class EmployeeComplaintSubmitWizard(models.TransientModel):
    _name = 'employee.complaint.submit.wizard'
    _description = 'Submit Employee Complaint Wizard'

    def action_confirm(self):
        complaint = self.env['employee.complaint'].browse(self._context.get('active_id'))
        if not complaint.is_creator:
            raise ValidationError(_("Only the creator can submit the complaint."))
        if complaint.state != 'draft':
            raise ValidationError(_("Only complaints in draft state can be submitted."))
        complaint.write({'state': 'submitted'})
        complaint.message_post(body=_("Complaint submitted."))
        
        # Notify the  (complainer committee)
        legal_group = self.env.ref('user_group.group_complainer_committee', raise_if_not_found=False)
        if legal_group:
            for user in legal_group.users:
                title = "New Complaint Submitted"
                message = f"A new complaint '{complaint.name}' has been submitted for your review."
                complaint.send_notification(message, user, title, model=complaint._name, res_id=complaint.id)
        return {'type': 'ir.actions.act_window_close'}

class EmployeeComplaintLegalReviewWizard(models.TransientModel):
    _name = 'employee.complaint.legal.review.wizard'
    _description = 'Committee Review Employee Complaint Wizard'

    decision_by_legalservice = fields.Text('Committee Decision', required=True)
    documents_by_legal_service = fields.Many2many('ir.attachment', relation='employee_complaint_legal_wizard_documents_rel', string='Documents by Committee', required=True)

    def action_confirm(self):
        complaint = self.env['employee.complaint'].browse(self._context.get('active_id'))
        if not complaint.is_legal_service:
            raise ValidationError(_("Only committee can review the complaint."))
        if complaint.state != 'submitted':
            raise ValidationError(_("Only submitted complaints can be reviewed by committee."))
        complaint.write({
            'state': 'legal_reviewed',
            'decision_by_legalservice': self.decision_by_legalservice,
            'documents_by_legal_service': [(6, 0, self.documents_by_legal_service.ids)],
        })
        complaint.message_post(body=_("Complaint reviewed by committee."))
        
        # Notify the complainer
        if complaint.employee_id.user_id:
            title = "Complaint Reviewed by Committee"
            message = f"Your complaint '{complaint.name}' has been reviewed by the committee."
            complaint.send_notification(message, complaint.employee_id.user_id, title, model=complaint._name, res_id=complaint.id)
        return {'type': 'ir.actions.act_window_close'}

class EmployeeComplaintAcceptLegalWizard(models.TransientModel):
    _name = 'employee.complaint.accept.legal.wizard'
    _description = 'Accept Committee Review Wizard'

    comment = fields.Text('Comment')

    def action_confirm(self):
        complaint = self.env['employee.complaint'].browse(self._context.get('active_id'))
        if not complaint.is_creator:
            raise ValidationError(_("Only the creator can accept the committee review."))
        if complaint.state != 'legal_reviewed':
            raise ValidationError(_("Only committee reviewed complaints can be accepted."))
        complaint.write({
            'state': 'accept_legal_review',
            'comment_accept_legal': self.comment,
        })
        complaint.message_post(body=_("Complaint accepted (committee review): %s") % (self.comment or 'No comment provided'))
        
        # Notify the committee
        legal_group = self.env.ref('user_group.group_complainer_committee', raise_if_not_found=False)
        if legal_group:
            for user in legal_group.users:
                title = "Committee Decision Accepted"
                message = f"The creator has accepted the legal decision for complaint '{complaint.name}'."
                complaint.send_notification(message, user, title, model=complaint._name, res_id=complaint.id)
        return {'type': 'ir.actions.act_window_close'}

class EmployeeComplaintRejectLegalWizard(models.TransientModel):
    _name = 'employee.complaint.reject.legal.wizard'
    _description = 'Reject Committee Review Wizard'

    comment = fields.Text('Comment', required=True)

    def action_confirm(self):
        complaint = self.env['employee.complaint'].browse(self._context.get('active_id'))
        if not complaint.is_creator:
            raise ValidationError(_("Only the creator can reject the committee review."))
        if complaint.state != 'legal_reviewed':
            raise ValidationError(_("Only committee reviewed complaints can be rejected."))
        complaint.write({
            'state': 'reject_legal_review',
            'comment_reject_legal': self.comment,
        })
        complaint.message_post(body=_("Complaint rejected (committee review): %s") % self.comment)
        
        # Notify the CEO
        ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
        if ceo_group:
            for user in ceo_group.users:
                title = "Complaint Escalated to CEO"
                message = f"Complaint '{complaint.name}' has been escalated to you for review after committee rejection."
                complaint.send_notification(message, user, title, model=complaint._name, res_id=complaint.id)
        return {'type': 'ir.actions.act_window_close'}

class EmployeeComplaintCEOWizard(models.TransientModel):
    _name = 'employee.complaint.ceo.review.wizard'
    _description = 'CEO Review Employee Complaint Wizard'

    decision_by_ceo = fields.Text('CEO Decision', required=True)

    def action_confirm(self):
        complaint = self.env['employee.complaint'].browse(self._context.get('active_id'))
        if not complaint.is_ceo:
            raise ValidationError(_("Only the CEO can review the complaint."))
        if complaint.state != 'reject_legal_review':
            raise ValidationError(_("Only rejected committee reviews can be reviewed by CEO."))
        complaint.write({
            'state': 'ceo_reviewed',
            'decision_by_ceo': self.decision_by_ceo,
        })
        complaint.message_post(body=_("Complaint reviewed by CEO."))
        
        # Notify the complainer
        if complaint.employee_id.user_id:
            title = "Complaint Reviewed by CEO"
            message = f"Your complaint '{complaint.name}' has been reviewed by the CEO."
            complaint.send_notification(message, complaint.employee_id.user_id, title, model=complaint._name, res_id=complaint.id)
        return {'type': 'ir.actions.act_window_close'}

class EmployeeComplaintAcceptCEOWizard(models.TransientModel):
    _name = 'employee.complaint.accept.ceo.wizard'
    _description = 'Accept CEO Review Wizard'

    comment = fields.Text('Comment')

    def action_confirm(self):
        complaint = self.env['employee.complaint'].browse(self._context.get('active_id'))
        if not complaint.is_creator:
            raise ValidationError(_("Only the creator can accept the CEO review."))
        if complaint.state != 'ceo_reviewed':
            raise ValidationError(_("Only CEO reviewed complaints can be accepted."))
        complaint.write({
            'state': 'accept_ceo_review',
            'comment_accept_ceo': self.comment,
        })
        complaint.message_post(body=_("Complaint accepted (CEO review): %s") % (self.comment or 'No comment provided'))
        
        # Notify the CEO
        ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
        if ceo_group:
            for user in ceo_group.users:
                title = "CEO Decision Accepted"
                message = f"The creator has accepted the CEO decision for complaint '{complaint.name}'."
                complaint.send_notification(message, user, title, model=complaint._name, res_id=complaint.id)
        return {'type': 'ir.actions.act_window_close'}

class EmployeeComplaintRejectCEOWizard(models.TransientModel):
    _name = 'employee.complaint.reject.ceo.wizard'
    _description = 'Reject CEO Review Wizard'

    comment = fields.Text('Comment', required=True)

    def action_confirm(self):
        complaint = self.env['employee.complaint'].browse(self._context.get('active_id'))
        if not complaint.is_creator:
            raise ValidationError(_("Only the creator can reject the CEO review."))
        if complaint.state != 'ceo_reviewed':
            raise ValidationError(_("Only CEO reviewed complaints can be rejected."))
        complaint.write({
            'state': 'reject_ceo_review',
            'comment_reject_ceo': self.comment,
        })
        complaint.message_post(body=_("Complaint rejected (CEO review): %s") % self.comment)
        
        # Notify the CEO
        ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
        if ceo_group:
            for user in ceo_group.users:
                title = "CEO Decision Rejected"
                message = f"The creator has rejected the CEO decision for complaint '{complaint.name}'."
                complaint.send_notification(message, user, title, model=complaint._name, res_id=complaint.id)
        return {'type': 'ir.actions.act_window_close'}