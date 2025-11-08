from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, timedelta
import logging

_logger = logging.getLogger(__name__)

class SubContract(models.Model):
    _name = 'sub.contract'
    _description = 'Subcontract'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Subcontract Reference', required=True, default='New', tracking=True, readonly=True)
    title = fields.Char('Title', required=True, tracking=True)
    parent_contract_id = fields.Many2one('customer.contract', string='Parent Contract', required=True, tracking=True, ondelete='cascade')
    subcontractor_id = fields.Many2one('res.partner', string='Subcontractor', domain=[('is_company', '=', True)], required=True, tracking=True)
    consultant_ids = fields.Many2many('res.partner', string='Consultants', domain=[('is_company', '=', True)], tracking=True)
    contract_type_id = fields.Many2one('contract.type', string='Contract Type', tracking=True)
    tag_ids = fields.Many2many('contract.tag', string='Tags', tracking=True)
    stage_id = fields.Many2one('contract.stage', string='Stage', default=lambda self: self.env['contract.stage'].search([('name', '=', 'Draft')], limit=1).id, group_expand='_read_group_stage_ids', tracking=True)
    contract_signing_date = fields.Date('Contract Signing Date', default=fields.Date.today(), tracking=True)
    start_date = fields.Date('Start Date', required=True, tracking=True)
    end_date = fields.Date('End Date', required=True, tracking=True)
    created_date = fields.Date('Created Date', default=fields.Date.today())
    responsible_uid = fields.Many2one('res.users', string='Responsible', tracking=True,  default=lambda self: self.env.user)
    description = fields.Html('Description')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted_legal', 'Submitted for Legal Review'),
        ('legal_approved', 'Approved by Legal'),
        ('ceo_approved', 'Approved by CEO'),
        ('confirmed', 'Confirmed'),
        ('active', 'Active'),
        ('expired_soon', 'Expired Soon'),
        ('expired', 'Expired'),
        ('rejected', 'Rejected'),
    ], string='Status', default='draft', tracking=True)
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id)
    payment_term = fields.Integer('Payment Terms', default=1, tracking=True)
    total_contract_value = fields.Monetary('Total Contract Value', currency_field='currency_id', tracking=True)
    tax_id = fields.Many2one('account.tax', string='Tax', tracking=True)
    total_after_tax = fields.Monetary('Total Value After Tax', currency_field='currency_id', compute='_compute_total_after_tax', store=True)
    contract_document = fields.Binary(string="Subcontract Document (PDF)")
    contract_attachment_id = fields.Many2many(
        'ir.attachment',
        string="Subcontract Attachments",
        compute='_compute_contract_attachment_id',
        inverse='_inverse_contract_attachment_id',
        readonly=False,
    )
    deliverable_ids = fields.One2many('contract.deliverable', 'subcontract_id', string='Deliverables')
    milestone_ids = fields.One2many('contract.milestone', 'subcontract_id', string='Milestones')
    payment_ids = fields.One2many('contract.payment', 'subcontract_id', string='Payments')
    paid_amount = fields.Monetary('Paid Amount', currency_field='currency_id', compute='_compute_paid_amount', store=True)
    remaining_amount = fields.Monetary('Remaining Amount', currency_field='currency_id', compute='_compute_paid_amount', store=True)
    legal_checker = fields.Many2one('hr.employee', string="Legal Checker", required=True)
    ceo_approver = fields.Many2one('hr.employee', string="CEO Approver", required=True)
    rejection_reason = fields.Text(string="Rejection Reason")
    is_legal_checker = fields.Boolean(compute='_compute_is_legal_checker', string="Is Legal Checker", store=False)
    is_ceo_approver = fields.Boolean(compute='_compute_is_ceo_approver', string="Is CEO Approver", store=False)
    is_creator = fields.Boolean(compute='_compute_is_creator', string="Is Creator", store=False)
    legal_person_comment = fields.Text(string="Legal Person Comment")
    ceo_person_comment = fields.Text(string="CEO Person Comment")
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments')
    
    is_confirm = fields.Boolean(compute='_compute_is_confirm', string="Is Confirm", store=False)
    
    
    # Validate payment terms to be positive and payment lines not exceeding payment terms
    @api.constrains('payment_term', 'payment_ids')
    def _check_payment_terms(self):
        for record in self:
            if record.payment_term <= 0:
                raise UserError(_("Payment Terms must be a positive integer."))
            if len(record.payment_ids) > record.payment_term:
                raise UserError(_("Number of payment lines cannot exceed the payment terms."))
    
    @api.depends('total_contract_value', 'tax_id')
    def _compute_total_after_tax(self):
        for record in self:
            if record.total_contract_value and record.tax_id:
                tax_amount = record.total_contract_value * record.tax_id.amount / 100
                record.total_after_tax = record.total_contract_value + tax_amount
            else:
                record.total_after_tax = record.total_contract_value or 0.0
    
    
    def _compute_is_confirm(self):
        for record in self:
            record.is_confirm = record.state == 'ceo_approved' and record.responsible_uid == self.env.user

    # Computed fields for role checks
    @api.depends('legal_checker')
    def _compute_is_legal_checker(self):
        for record in self:
            record.is_legal_checker = record.legal_checker.user_id == self.env.user

    @api.depends('ceo_approver')
    def _compute_is_ceo_approver(self):
        for record in self:
            record.is_ceo_approver = record.ceo_approver.user_id == self.env.user

    @api.depends('responsible_uid')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.responsible_uid == self.env.user

    # Notification method
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })
        user.notify_info(message=message, title=title)

    # Computed fields
    @api.depends('payment_ids.amount_paid')
    def _compute_paid_amount(self):
        for record in self:
            # Sum of paid amounts from all payments
            paid = sum(record.payment_ids.mapped('amount_paid'))
            record.paid_amount = paid
            # Remaining amount is total contract value minus paid amount
            record.remaining_amount = (record.total_after_tax or 0.0) - paid
                
    @api.depends('paid_amount')
    def _compute_remaining_amount(self):
        for record in self:
            record.remaining_amount = (record.total_contract_value or 0) - (record.paid_amount or 0)

    # Date validations
    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for record in self:
            if record.start_date and record.end_date:
                if record.start_date > record.end_date:
                    raise UserError(_("Start Date must be before End Date."))

    @api.constrains('start_date', 'end_date', 'parent_contract_id')
    def _check_dates_within_parent(self):
        for record in self:
            if record.parent_contract_id:
                if not (record.parent_contract_id.start_date <= record.start_date <= record.parent_contract_id.end_date):
                    raise UserError(_("Subcontract Start Date must be within the Parent Contract's date range."))
                if not (record.parent_contract_id.start_date <= record.end_date <= record.parent_contract_id.end_date):
                    raise UserError(_("Subcontract End Date must be within the Parent Contract's date range."))

    @api.depends('contract_document')
    def _compute_contract_attachment_id(self):
        Attachment = self.env['ir.attachment']
        for record in self:
            if record.contract_document:
                attachment = Attachment.search([
                    ('res_model', '=', 'sub.contract'),
                    ('res_id', '=', record.id),
                    ('res_field', '=', 'contract_document'),
                ], limit=1)
                if not attachment:
                    attachment = Attachment.create({
                        'name': f"{record.name or 'Subcontract'}_Template.pdf",
                        'datas': record.contract_document,
                        'res_model': 'sub.contract',
                        'res_id': record.id,
                        'res_field': 'contract_document',
                        'type': 'binary',
                    })
                record.contract_attachment_id = [(6, 0, [attachment.id])]
            else:
                record.contract_attachment_id = [(5, 0, 0)]

    def _inverse_contract_attachment_id(self):
        for record in self:
            if record.contract_attachment_id:
                attachment = record.contract_attachment_id[0]
                record.contract_document = attachment.datas
            else:
                record.contract_document = False

    @api.model_create_multi
    def create(self, val_list):
        for vals in val_list:
            subcontractor_name = ''
            title = vals.get('title', False)

            # Get subcontractor name if provided
            if vals.get('subcontractor_id'):
                subcontractor = self.env['res.partner'].browse(vals['subcontractor_id'])
                subcontractor_name = subcontractor.name or ''

            # Build Subcontract name dynamically
            if subcontractor_name and title:
                vals['name'] = f"{subcontractor_name} - Subcontract - {title}"
            elif subcontractor_name:
                vals['name'] = f"{subcontractor_name} - Subcontract"
            elif title:
                vals['name'] = f"Subcontract - {title}"
            else:
                vals['name'] = _('Subcontract - No Title')

        records = super().create(val_list)
        self.update_contract_states()
        return records

    def write(self, values):
        res = super().write(values)
        self.update_contract_states()
        return res

    @api.depends('end_date', 'state')
    def _compute_state(self):
        for record in self:
            if record.state in ['expired', 'submitted_legal', 'legal_approved', 'ceo_approved', 'rejected']:
                continue
            if record.end_date and record.end_date < fields.Date.today():
                record.state = 'expired'
            elif record.end_date and record.end_date <= fields.Date.today() + timedelta(days=30):
                record.state = 'expired_soon'
            elif record.state == 'confirmed':
                record.state = 'active'

    @api.model
    def update_contract_states(self):
        contracts = self.search([('state', 'in', ['confirmed', 'active'])])
        contracts._compute_state()
        expired_soon = contracts.filtered(lambda c: c.state == 'expired_soon')
        for contract in expired_soon:
            message = _("Subcontract nearing expiration. Please renew or update.")
            title = _("Expired Soon Notification")
            contract.message_post(body=message, subject=title)
            if contract.responsible_uid:
                contract.send_notification(message=message, user=contract.responsible_uid, title=title, model=self._name, res_id=contract.id)

    def action_submit_for_legal(self):
        for record in self:
            if record.state != 'draft':
                raise ValidationError(_("Only draft subcontracts can be submitted for legal review."))
            if record.responsible_uid != self.env.user:
                raise ValidationError(_("Only the responsible user can submit the subcontract."))
            record.state = 'submitted_legal'
            record.title = f"Subcontract {record.name} submitted by {record.responsible_uid.name} on {fields.Date.today()}"
            message = f"Subcontract {record.name} needs your legal review."
            title = f"Subcontract {record.name} Legal Review"
            self.env.user.notify_success(message="Subcontract submitted successfully", title="Success")
            if record.legal_checker.user_id:
                record.send_notification(message=message, user=record.legal_checker.user_id, title=title, model=self._name, res_id=record.id)

    def action_legal_approve(self):
        """Open Legal Approval Wizard"""
        for record in self:
            if record.state != 'submitted_legal':
                raise ValidationError(_("Only contracts submitted for legal review can be approved by legal."))
            if not record.is_legal_checker:
                raise ValidationError(_("You are not authorized to approve this contract for legal review."))

            return {
                'name': _('Legal Approval'),
                'type': 'ir.actions.act_window',
                'res_model': 'wizard.approve.contract',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_res_model': record._name,
                    'default_res_id': record.id,
                },
            }

    def action_ceo_approve(self):
        """Open CEO Approval Wizard"""
        for record in self:
            if record.state != 'legal_approved':
                raise ValidationError(_("Only contracts approved by legal can be approved by CEO."))
            if not record.is_ceo_approver:
                raise ValidationError(_("You are not authorized to approve this contract as CEO."))

            return {
                'name': _('CEO Approval'),
                'type': 'ir.actions.act_window',
                'res_model': 'wizard.approve.contract',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_res_model': record._name,
                    'default_res_id': record.id,
                },
            }

    def action_confirm(self):
        for record in self:
            if record.state != 'ceo_approved':
                raise ValidationError(_("Only subcontracts approved by CEO can be confirmed."))
            record.state = 'confirmed'
            message = f"Subcontract {record.name} has been confirmed."
            title = f"Subcontract {record.name} Confirmed"
            self.env.user.notify_success(message="Subcontract confirmed successfully", title="Success")
            record.send_notification(message=message, user=record.responsible_uid, title=title, model=self._name, res_id=record.id)

    def action_reject(self):
        for record in self:
            if record.state not in ['submitted_legal', 'legal_approved']:
                raise ValidationError(_("You can only reject a subcontract in the 'Submitted for Legal Review' or 'Approved by Legal' state."))
            return {
                'name': 'Reject Subcontract',
                'type': 'ir.actions.act_window',
                'res_model': 'wizard.reject.contract',
                'view_mode': 'form',
                'view_type': 'form',
                'target': 'new',
                'context': {'default_rejection_reason': record.rejection_reason},
            }

    def action_reset_to_draft(self):
        for record in self:
            if record.state != 'rejected':
                raise ValidationError(_("Only rejected subcontracts can be reset to draft."))
            if record.responsible_uid != self.env.user:
                raise ValidationError(_("Only the responsible user can reset the subcontract to draft."))
            record.state = 'draft'
            record.rejection_reason = False
            message = f"Subcontract {record.name} has been reset to draft."
            title = f"Subcontract {record.name} Reset to Draft"
            self.env.user.notify_success(message="Subcontract reset to draft successfully", title="Success")
            if record.legal_checker.user_id:
                record.send_notification(message=message, user=record.legal_checker.user_id, title=title, model=self._name, res_id=record.id)

    def action_send_email(self):
        self.ensure_one()

        template = self.env.ref(
            'customer_contracts_management.email_template_contract_notification',
            raise_if_not_found=False
        )
        compose_form = self.env.ref('mail.email_compose_message_wizard_form', False)

        ctx = {
            'default_model': 'customer.contract',
            'default_res_ids': [self.id],  # ✅ Correct format
            'default_use_template': bool(template),
            'default_template_id': template.id if template else False,
            'default_composition_mode': 'comment',
            'default_partner_ids': [self.subcontractor_id.id],  # ✅ Prefill recipient
            'default_subject': _('Contract Notification: %s') % self.name,
            'default_body': _(
                "Dear %s,<br/><br/>"
                "Please find attached the contract document for your reference.<br/><br/>"
                "Best regards,<br/>%s"
            ) % (self.subcontractor_id.name or '', self.env.user.name or ''),
            'default_attachment_ids': self.contract_attachment_id.ids,  # ✅ Attach PDF
            'mark_so_as_sent': True,
            'force_email': True,
        }

        return {
            'name': _('Send Contract Email'),
            'type': 'ir.actions.act_window',
            'res_model': 'mail.compose.message',
            'view_mode': 'form',
            'views': [(compose_form.id, 'form')],
            'target': 'new',
            'context': ctx,
        }

    def action_create_invoice(self):
        if self.state != 'active':
            raise UserError(_("Invoices can only be created for active subcontracts."))
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.subcontractor_id.id,
            'invoice_date': fields.Date.today(),
            'invoice_line_ids': [(0, 0, {
                'name': self.description or 'Subcontract Service',
                'quantity': 1,
                'price_unit': self.total_contract_value,
            })],
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': invoice.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_renew(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Renew Subcontract'),
            'res_model': 'contract.renew.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_subcontract_id': self.id},
        }

    def _read_group_stage_ids(self, stages, domain, order=None):
        return stages.search([], order=order or 'sequence asc')

    def _get_report_base_filename(self):
        self.ensure_one()
        return 'sub-contract-%s' % self.name