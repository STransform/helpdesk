from odoo import models, fields, api
from datetime import timedelta

class ContractMilestone(models.Model):
    _name = 'contract.milestone'
    _description = 'Contract Milestone'
    _inherit = ['mail.thread']

    contract_id = fields.Many2one('customer.contract', string='Contract', ondelete='cascade')
    subcontract_id = fields.Many2one('sub.contract', string='Subcontract', ondelete='cascade')
    description = fields.Text('Milestone Description', required=True)
    planned_amount = fields.Monetary('Planned Amount', currency_field='currency_id', required=True)
    paid_amount = fields.Monetary('Paid Amount', currency_field='currency_id', compute='_compute_paid_amount')
    remaining_amount = fields.Monetary('Remaining Amount', currency_field='currency_id', compute='_compute_remaining_amount')
    due_date = fields.Date('Due Date', required=True)
    invoice_id = fields.Many2one('account.move', string='Invoice Reference')
    currency_id = fields.Many2one('res.currency', related='contract_id.currency_id')


    @api.depends('invoice_id')
    def _compute_paid_amount(self):
        for record in self:
            if record.invoice_id and record.invoice_id.payment_state == 'paid':
                record.paid_amount = record.planned_amount
            else:
                record.paid_amount = 0.0

    @api.depends('planned_amount', 'paid_amount')
    def _compute_remaining_amount(self):
        for record in self:
            record.remaining_amount = record.planned_amount - record.paid_amount