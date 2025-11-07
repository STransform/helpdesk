from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import timedelta

class ContractPayment(models.Model):
    _name = 'contract.payment'
    _description = 'Contract Payment'
    _inherit = ['mail.thread']

    contract_id = fields.Many2one('customer.contract', string='Contract', ondelete='cascade', tracking=True)
    subcontract_id = fields.Many2one('sub.contract', string='Subcontract', ondelete='cascade', tracking=True)
    description = fields.Char('Payment Description', required=True)
    percentage = fields.Float('Percentage (%)', required=True, tracking=True)
    amount = fields.Monetary('Amount', currency_field='currency_id', compute='_compute_amount', store=True)
    amount_after_tax = fields.Monetary('Amount After Tax', currency_field='currency_id', compute='_compute_amount_after_tax', store=True)
    due_date = fields.Date('Due Date', required=True)
    invoice_id = fields.Many2one('account.move', string='Invoice/Bill Reference', tracking=True)
    payment_state = fields.Selection([
        ('not_paid', 'Not Paid'),
        ('partial', 'Partially Paid'),
        ('paid', 'Paid'),
    ], string='Payment Status', compute='_compute_payment_state', store=True)
    amount_paid = fields.Monetary('Amount Paid', currency_field='currency_id', compute="_compute_amount_paid", store=True)
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id, store=True)
    move_type = fields.Selection([
        ('out_invoice', 'Customer Invoice'),
        ('in_invoice', 'Vendor Bill'),
    ], compute='_compute_move_type', store=True)
    has_invoice = fields.Boolean(string="Has Invoice", compute="_compute_has_invoice")


    # Compute Amount Paid
    @api.depends('invoice_id.amount_total', 'invoice_id.amount_residual')
    def _compute_amount_paid(self):
        for rec in self:
            if rec.invoice_id:
                # Amount already paid = Total invoice amount - residual
                rec.amount_paid = rec.invoice_id.amount_total - rec.invoice_id.amount_residual
            else:
                rec.amount_paid = 0.0

    # Automatically determine move type
    @api.depends('contract_id', 'subcontract_id')
    def _compute_move_type(self):
        for rec in self:
            if rec.contract_id:
                rec.move_type = 'out_invoice'
            elif rec.subcontract_id:
                rec.move_type = 'in_invoice'
            else:
                rec.move_type = False

    # Compute amount based on percentage
    @api.depends('percentage', 'contract_id.total_contract_value', 'subcontract_id.total_contract_value')
    def _compute_amount(self):
        for rec in self:
            if rec.contract_id.total_contract_value and rec.percentage:
                rec.amount = rec.contract_id.total_contract_value * rec.percentage / 100
            elif rec.subcontract_id.total_contract_value and rec.percentage:
                rec.amount = rec.subcontract_id.total_contract_value * rec.percentage / 100
            else:
                rec.amount = 0.0
                
    # compute amount after tax
    @api.depends('amount', 'contract_id.tax_id', 'subcontract_id.tax_id')
    def _compute_amount_after_tax(self):
        for rec in self:
            tax_amount = 0.0
            if rec.contract_id and rec.contract_id.tax_id:
                tax_amount = rec.amount * rec.contract_id.tax_id.amount / 100
            elif rec.subcontract_id and rec.subcontract_id.tax_id:
                tax_amount = rec.amount * rec.subcontract_id.tax_id.amount / 100
            rec.amount_after_tax = rec.amount + tax_amount

    # Compute payment state
    @api.depends('invoice_id.payment_state')
    def _compute_payment_state(self):
        for rec in self:
            if not rec.invoice_id:
                rec.payment_state = 'not_paid'
            else:
                rec.payment_state = (
                    'paid' if rec.invoice_id.payment_state == 'paid'
                    else 'partial' if rec.invoice_id.payment_state == 'partial'
                    else 'not_paid'
                )

    # Compute if invoice exists (for button visibility)
    def _compute_has_invoice(self):
        for rec in self:
            rec.has_invoice = bool(rec.invoice_id)

    # Validation: Total percentage <= 100%
    @api.constrains('percentage')
    def _check_total_percentage(self):
        for rec in self:
            total = 0
            if rec.contract_id:
                total = sum(rec.contract_id.payment_ids.mapped('percentage'))
            elif rec.subcontract_id:
                total = sum(rec.subcontract_id.payment_ids.mapped('percentage'))

            if total > 100:
                raise ValidationError(_("Total payment percentage for this contract/subcontract cannot exceed 100%."))

    # Button: Create Invoice or Bill
    def action_create_invoice_or_bill(self):
        for rec in self:
            if rec.invoice_id:
                raise UserError(_("An invoice or bill already exists for this payment."))
            
            
            taxes = []
            if rec.contract_id and rec.contract_id.tax_id:
                taxes = [(6, 0, rec.contract_id.tax_id.ids)]

            if rec.subcontract_id and rec.subcontract_id.tax_id:
                taxes = [(6, 0, rec.subcontract_id.tax_id.ids)]
            
            
            
            move_vals = {
                'move_type': rec.move_type,
                'invoice_date': fields.Date.today(),
                'invoice_date_due': rec.due_date,
                'currency_id': rec.currency_id.id,
                'invoice_line_ids': [(0, 0, {
                    'name': rec.description or _("Contract Payment"),
                    'quantity': 1,
                    'tax_ids': taxes,
                    'price_unit': rec.amount,
                })]
            }

            if rec.move_type == 'out_invoice' and rec.contract_id:
                move_vals['partner_id'] = rec.contract_id.customer_id.id
            elif rec.move_type == 'in_invoice' and rec.subcontract_id:
                move_vals['partner_id'] = rec.subcontract_id.subcontractor_id.id
            else:
                raise UserError(_("Partner not found for invoice/bill creation."))

            move = self.env['account.move'].create(move_vals)
            rec.invoice_id = move.id

            return {
                'type': 'ir.actions.act_window',
                'name': _('Invoice/Bill'),
                'res_model': 'account.move',
                'view_mode': 'form',
                'res_id': move.id,
                'target': 'current',
            }

    # Smart button action to open invoice
    def action_view_invoice(self):
        self.ensure_one()
        if not self.invoice_id:
            raise UserError(_("No invoice or bill is linked to this payment."))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Invoice/Bill'),
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': self.invoice_id.id,
            'target': 'current',
        }
