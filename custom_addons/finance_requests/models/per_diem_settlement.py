from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class PerDiemSettlement(models.Model):
    _name = 'per.diem.settlement'
    _description = 'Per Diem Settlement'
    _rec_name = 'employee_id'

    per_diem_request_id = fields.Many2one('per.diem.request', string='Per Diem Request', required=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    date = fields.Date(string='Settlement Date', required=True, default=fields.Date.context_today)
    description = fields.Text(string='Description')
    attachment_ids = fields.Many2many(
        'ir.attachment', string='Attachments',
        help="Attach documents related to this settlement.",
        required=True
    )
    line_ids = fields.One2many('per.diem.settlement.line', 'settlement_id', string='Settlement Lines')
    total_received = fields.Float(string='Total Received', compute='_compute_totals', store=True)
    total_expense = fields.Float(string='Total Expense', compute='_compute_totals', store=True)
    total_return = fields.Float(string='Total Return Amount', compute='_compute_totals', store=True)

    @api.depends('line_ids.received_amount', 'line_ids.expense_amount', 'line_ids.return_amount')
    def _compute_totals(self):
        for record in self:
            record.total_received = sum(line.received_amount for line in record.line_ids)
            record.total_expense = sum(line.expense_amount for line in record.line_ids)
            record.total_return = sum(line.return_amount for line in record.line_ids)

    @api.constrains('line_ids')
    def _check_lines(self):
        for record in self:
            if not record.line_ids:
                raise ValidationError(_('Please add at least one settlement line.'))
    
    @api.constrains('attachment_ids')
    def _check_attachment(self):
        for record in self:
            if not record.attachment_ids:
                raise ValidationError("Please attach at least one document.")

    @api.constrains('date', 'per_diem_request_id')
    def _check_settlement_date(self):
        for record in self:
            if record.date <= record.per_diem_request_id.end_date:
                raise ValidationError(
                    _('Settlement date must be after the end date of the Per Diem Request.')
                )

    @api.constrains('employee_id', 'per_diem_request_id')
    def _check_employee_in_request(self):
        for record in self:
            employee_ids = record.per_diem_request_id.line_ids.mapped('employee_id.id')
            if record.employee_id.id not in employee_ids:
                raise ValidationError(
                    _('The selected employee is not part of the Per Diem Request.')
                )


    @api.constrains('line_ids', 'per_diem_request_id')
    def _check_line_dates(self):
        for record in self:
            start_date = record.per_diem_request_id.start_date
            end_date = record.per_diem_request_id.end_date
            for line in record.line_ids:
                if not (start_date <= line.date <= end_date):
                    raise ValidationError(
                        _('Settlement line date must be between the start and end date of the Per Diem Request.')
                    )



class PerDiemSettlementLine(models.Model):
    _name = 'per.diem.settlement.line'
    _description = 'Per Diem Settlement Line'

    settlement_id = fields.Many2one('per.diem.settlement', string='Settlement', required=True)
    date = fields.Date(string='Date', required=True)
    reason = fields.Text(string='Reason/Description')
    received_amount = fields.Float(string='Received Amount', required=True)
    expense_amount = fields.Float(string='Expense Amount', required=True)
    return_amount = fields.Float(string='Return Amount', compute='_compute_return_amount', store=True)
    attachment_ids = fields.Many2many(
        'ir.attachment', string='Attachments',
        help="Attach documents related to this line.",
        required=True
    )

    @api.depends('received_amount', 'expense_amount')
    def _compute_return_amount(self):
        for line in self:
            line.return_amount = line.received_amount - line.expense_amount

    