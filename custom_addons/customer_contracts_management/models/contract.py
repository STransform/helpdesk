from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime, timedelta
import logging

_logger = logging.getLogger(__name__)

class Contract(models.Model):
    _name = 'customer.contract'
    _description = 'Customer Contract'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Contract Reference', required=True, default='New', tracking=True, readonly=True)
    title = fields.Char('Title', required=True, tracking=True)
    customer_id = fields.Many2one('res.partner', string='Client', required=True, tracking=True)
    contract_type_id = fields.Many2one('contract.type', string='Contract Type', tracking=True)
    tag_ids = fields.Many2many('contract.tag', string='Tags', tracking=True)
    stage_id = fields.Many2one('contract.stage', string='Stage', default=lambda self: self.env['contract.stage'].search([('name', '=', 'Draft')], limit=1).id, group_expand='_read_group_stage_ids', tracking=True)
    contract_signing_date = fields.Date('Contract Signing Date', default=fields.Date.today(), tracking=True)
    start_date = fields.Date('Start Date', required=True, tracking=True)
    end_date = fields.Date('End Date', required=True, tracking=True)
    created_date = fields.Date('Created Date', default=fields.Date.today())
    responsible_uid = fields.Many2one('res.users', string='Responsible', tracking=True)
    parent_contract_id = fields.Many2one('customer.contract', string='Parent Contract', tracking=True)
    child_contract_ids = fields.One2many('customer.contract', 'parent_contract_id', string='Child Contracts')
    description = fields.Html('Description')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('active', 'Active'),
        ('expired_soon', 'Expired Soon'),
        ('expired', 'Expired'),
    ], string='Status', default='draft', tracking=True)

    # invoice_ids = fields.One2many('account.move', 'contract_id', string='Invoices')
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id)
    renew_wizard_ids = fields.One2many('contract.renew.wizard', 'contract_id', string='Renewal Wizards')
    payment_term_id = fields.Many2one('account.payment.term', string='Payment Terms')
    total_contract_value = fields.Monetary('Total Contract Value', currency_field='currency_id', tracking=True)
    
    
    contract_document = fields.Binary(string="Contract Document (PDF)")
    contract_attachment_id = fields.Many2many(
        'ir.attachment',
        string="Contract Attachments",
        compute='_compute_contract_attachment_id',
        inverse='_inverse_contract_attachment_id',
        readonly=False,
    )
    
    
    # Project Scope and Deliverable Fields
    deliverable_ids = fields.One2many('contract.deliverable', 'contract_id', string='Deliverables')
    
    # Payment and Milestone Fields
    milestone_ids = fields.One2many('contract.milestone', 'contract_id', string='Milestones')


    # date validations
    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for record in self:
            if record.start_date and record.end_date:
                if record.start_date > record.end_date:
                    raise UserError(_("Start Date must be before End Date."))
   
    @api.depends('contract_document')
    def _compute_contract_attachment_id(self):
        Attachment = self.env['ir.attachment']
        for record in self:
            if record.contract_document:
                # Create or update attachment
                attachment = Attachment.search([
                    ('res_model', '=', 'contract.contract'),
                    ('res_id', '=', record.id),
                    ('res_field', '=', 'contract_document'),
                ], limit=1)
                if not attachment:
                    attachment = Attachment.create({
                        'name': f"{record.name or 'Main Contract'}_Template.pdf",
                        'datas': record.contract_document,
                        'res_model': 'contract.contract',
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

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('customer.contract') or 'New'
        self.update_contract_states()
        return super().create(vals)
    
    @api.model
    def write(self, values):
        res = super().write(values)
        self.update_contract_states()
        return res

    @api.depends('end_date', 'state')
    def _compute_state(self):
        for record in self:
            if record.state == 'expired':
                continue
            if record.end_date and record.end_date < fields.Date.today():
                record.state = 'expired'
            elif record.end_date and record.end_date <= fields.Date.today() + timedelta(days=30):
                record.state = 'expired_soon'
            elif record.state == 'confirmed':
                record.state = 'active'

    @api.model
    def update_contract_states(self):
        """Cron job to update expired/soon states"""
        contracts = self.search([('state', 'in', ['confirmed', 'active'])])
        contracts._compute_state()
        # Send email for expired soon
        expired_soon = contracts.filtered(lambda c: c.state == 'expired_soon')
        for contract in expired_soon:
            contract.message_post(body=_("Contract nearing expiration. Please renew or update."), subject=_("Expired Soon Notification"))

    def action_confirm(self):
        self.state = 'confirmed'
        
    def action_set_to_draft(self):
        self.ensure_one()
        self.state = 'draft'

    def action_send_email(self):
        self.ensure_one()
        if not self.customer_id.email:
            raise UserError(_("Customer email is required."))
        template = self.env.ref('customer_contracts_management.email_template_contract_notification', raise_if_not_found=False)
        if template:
            template.send_mail(self.id, force_send=True)
        else:
            # Fallback email
            mail = self.env['mail.mail'].create({
                'subject': _('Contract Notification: %s') % self.name,
                'body_html': _('Please find your contract attached: <a href="/web/content/?id=%s&model=customer.contract&field=datas&filename=%s.pdf">Download</a>') % (self.id, self.name),
                'email_to': self.customer_id.email,
                'author_id': self.env.user.partner_id.id,
            })
            mail.send()

    def action_create_invoice(self):
        if self.state != 'active':
            raise UserError(_("Invoices can only be created for active contracts."))
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': self.customer_id.id,
            'invoice_date': self.next_billing_date,
            'invoice_line_ids': [(0, 0, {
                'name': self.description or 'Contract Service',
                'product_id': self.product_id.id,
                'quantity': 1,
                'price_unit': self.price,
            })],
            # 'contract_id': self.id,  # Link back to contract
        })
        self.next_billing_date = invoice.invoice_date + timedelta(days=30)  # Monthly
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
            'name': _('Renew Contract'),
            'res_model': 'contract.renew.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_contract_id': self.id},
        }

    def _read_group_stage_ids(self, stages, domain, order=None):
        return stages.search([], order=order or 'sequence asc')

    # PDF Report
    def _get_report_base_filename(self):
        self.ensure_one()
        return 'customer-contract-%s' % self.name


