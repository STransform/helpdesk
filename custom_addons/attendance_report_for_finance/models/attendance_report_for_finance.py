from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, date
from babel.dates import format_date
from dateutil.relativedelta import relativedelta
import babel

class HRAttendanceReport(models.Model):
    _name = 'hr.attendance.report.for.finance'
    _description = 'Attendance Report For Finance'
    _rec_name = 'title'
    _order = 'create_date desc'


    title = fields.Char(string='Title', required=True, compute="_compute_title")
    attendance_report_line_ids = fields.One2many('hr.attendance.report.for.finance.line', 'attendance_report_id', string='Attendance Report Lines')
    start_date = fields.Date(string='Start Date', required=True,default=lambda self: fields.Date.to_string(date.today().replace(day=1)),)
    end_date = fields.Date(string='End Date', required=True,default=lambda self: fields.Date.to_string(
            (datetime.now() + relativedelta(months=+1, day=1, days=-1)).date()
        ))
    attachment_ids = fields.Many2many(
            'ir.attachment', string='Attachments',
            help="Attach documents related to this training session.",
            required=True
        )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', "Confirmed"),
    ], string='Status', default='draft')

    @api.constrains('start_date')
    def _check_unique_month(self):
        for rec in self:
            start_month = rec.start_date.strftime('%Y-%m')
            existing_report = self.env['hr.attendance.report.for.finance'].search([
                ('start_date', '>=', rec.start_date.replace(day=1)),
                ('start_date', '<', rec.start_date.replace(day=1) + relativedelta(months=1)),
                ('id', '!=', rec.id)  # Exclude current record when updating
            ], limit=1)

            if existing_report:
                raise ValidationError(_("An attendance report for this month already exists."))
            
    def action_confirm(self):
        if self.state != 'draft':
            raise ValidationError("You can only confirm a draft attendance report.")
        
        self.state = 'confirm'
        self.env.user.notify_success(message="Attendance Report Confirmed Successfully")
    
    def action_reset(self):
        if self.state != 'confirm':
            raise ValidationError("You can only reset a confirmed attendance report.")
        self.state = 'draft'
        self.env.user.notify_success(message="Attendance Report Reset Successfully")
    

    @api.depends('start_date','end_date')
    def _compute_title(self):
        for rec in self:
            if rec.start_date and rec.end_date:
                if rec.start_date > rec.end_date:
                    raise ValidationError("The start date must be before the end date.")
                locale = self.env.user.lang or "en_US"
                formatted_start_date = babel.dates.format_date(
                    date=rec.start_date, format="MMMM y", locale=locale
                )
                rec.title = f"Attendance Report for {formatted_start_date}"
            else:
                rec.title = "Attendance Report"


    @api.constrains('attendance_report_line_ids')
    def _check_at_least_one_line(self):
        """
        Ensure that at least one line is added to the attendance report.
        """
        for rec in self:
            if not rec.attendance_report_line_ids:
                raise ValidationError(_("You must add at least one line to the attendance report."))



class HRAttendanceReportline(models.Model):
    _name = 'hr.attendance.report.for.finance.line'
    _description = 'Attendance Report For Finance Line'
    _rec_name = 'employee_id'
    _order = 'create_date desc'


    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    attendance_report_id = fields.Many2one('hr.attendance.report.for.finance', string='Attendance Report')
    absent_hours = fields.Float(string='Absent Hours')
    absent_days = fields.Integer(string='Transport Absent')
    start_date = fields.Date(string='Start Date', related='attendance_report_id.start_date')
    end_date = fields.Date(string='End Date', related='attendance_report_id.end_date')
    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id)
    absent_hours_amount = fields.Monetary(string='Absent Hours Amount', compute='_compute_absent_hours_amount')
    absent_days_amount = fields.Monetary(string='Absent Days Amount', compute='_compute_absent_days_amount')
    state = fields.Selection(related='attendance_report_id.state', string="Status", store=True)


    @api.depends('absent_hours', 'currency_id')
    def _compute_absent_hours_amount(self):
        for rec in self:
            rec.absent_hours_amount = 0.0
            if rec.employee_id:
                active_contract = self.env['hr.contract'].search([
                    ('employee_id', '=', rec.employee_id.id),
                    ('state', '=', 'open')  # 'open' means active contract
                ], limit=1)

                if not active_contract:
                    raise ValidationError(
                        f"{rec.employee_id.name} does not have an active contract!"
                    )
                rec.absent_hours_amount = rec.absent_hours * (active_contract.wage / 240)
    
    @api.depends('absent_days', 'currency_id')
    def _compute_absent_days_amount(self):
        for rec in self:
            rec.absent_days_amount = 0.0
            if rec.employee_id:
                active_contract = self.env['hr.contract'].search([
                    ('employee_id', '=', rec.employee_id.id),
                    ('state', '=', 'open')  # 'open' means active contract
                ], limit=1)

                if not active_contract:
                    raise ValidationError(
                        f"{rec.employee_id.name} does not have an active contract!"
                    )
                rec.absent_days_amount = rec.absent_days * (active_contract.transport_allowance / 30)

    @api.onchange('employee_id')
    def _onchange_employee(self):
        if self.absent_days and self.absent_days < 0:
            raise ValidationError("Absent days cannot be negative.")
        if self.employee_id:
            active_contract = self.env['hr.contract'].search([
                ('employee_id', '=', self.employee_id.id),
                ('state', '=', 'open')  # 'open' means active contract
            ], limit=1)

            if not active_contract:
                raise ValidationError(
                    f"{self.employee_id.name} does not have an active contract!"
                    )
