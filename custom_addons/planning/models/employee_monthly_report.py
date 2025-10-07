from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class EmployeeMonthlyReport(models.Model):
    _name = 'planning.employee.monthly.report'
    _description = 'Employee Monthly Report'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'year desc, start_date desc, employee_id'
    _rec_name = 'employee_id'
    
    def _default_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)

    def _get_list_of_year(self):
        current_year = fields.Date.today().year
        return [(str(y), str(y)) for y in range(current_year - 2, current_year + 5)]
    
    employee_id = fields.Many2one(
        'hr.employee',
        string="Employee",
        default=_default_employee,
        required=True,
        tracking=True
    )
    department_id = fields.Many2one(
        'hr.department',
        string="Department",
        related='employee_id.department_id',
        store=True,
        tracking=True
    )
    
    start_date = fields.Date(
        string="Start Date",
        required=True,
        tracking=True
    )
    end_date = fields.Date(
        string="End Date",
        required=True,
        tracking=True
    )

    year = fields.Selection(selection=_get_list_of_year, string="Year", required=True, tracking=True)
    
    detail_report_ids = fields.One2many(
        'planning.employee.monthly.report.detail',
        'report_id',
        string="Detail Report",
        tracking=True
    )
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], string="Status", default="draft", tracking=True)

    rejection_reason = fields.Text(
        string="Rejection Reason",
        readonly=True,
        tracking=True
    )

    is_employee = fields.Boolean(
        string="Is Editable",
        compute="_compute_is_employee",
        store=False,
        tracking=True
    )
    is_manager = fields.Boolean(
        string="Is Manager",
        compute="_compute_is_manager",
        store=False,
        tracking=True
    )
    @api.depends('employee_id')
    def _compute_is_employee(self):
        for rec in self:
            rec.is_employee = rec.employee_id.user_id == self.env.user
    
    @api.depends('department_id')
    def _compute_is_manager(self):
        for rec in self:
            rec.is_manager = rec.employee_id.department_id.manager_id.user_id == self.env.user
            
    def action_submit(self):
        for rec in self:
            if rec.employee_id.user_id != self.env.user:
                raise ValidationError(_("You can only submit your own report."))
            rec.state = 'submitted'

    def action_approve(self):
        for rec in self:
            manager = rec.employee_id.department_id.manager_id
            if not manager or manager.user_id != self.env.user:
                raise ValidationError(_("Only the department manager can approve this report."))
            rec.state = 'approved'
    
    def action_set_to_draft(self):
        """Reset report to draft state"""
        for rec in self:
            if rec.state != 'rejected':
                raise ValidationError(_("Only Rejected reports can be set to draft."))
            rec.state = 'draft'


    def action_reject(self):
        """Open wizard for rejection comment"""
        self.ensure_one()
        manager = self.employee_id.department_id.manager_id
        if not manager or manager.user_id != self.env.user:
            raise ValidationError(_("Only the department manager can reject this report."))

        return {
        'type': 'ir.actions.act_window',
        'name': _('Reject Report'), 
        'res_model': 'employee.monthly.report.reject.wizard',
        'view_mode': 'form',
        'target': 'new',
        'context': {'default_report_id': self.id},
    }

    @api.constrains('start_date', 'end_date', 'year', 'employee_id')
    def _check_dates_and_year(self):
        """Validate start_date, end_date, year, and check for date overlaps when saving the record."""
        for record in self:
            # Check if start_date and end_date are set
            if not record.start_date or not record.end_date:
                raise ValidationError(_("Start Date and End Date are required."))
            
            # Check if end_date is not before start_date
            if record.end_date < record.start_date:
                raise ValidationError(_("End Date cannot be before Start Date."))
            
            # Check if start_date and end_date years match the selected year
            start_year = record.start_date.year
            end_year = record.end_date.year
            selected_year = int(record.year)
            
            if start_year != selected_year or end_year != selected_year:
                raise ValidationError(
                    _("Start Date and End Date must be in the selected year (%s).") % record.year
                )

            # Check for date overlaps with other reports for the same employee
            overlapping_reports = self.env['planning.employee.monthly.report'].search([
                ('employee_id', '=', record.employee_id.id),
                ('id', '!=', record.id),  # Exclude the current record
                ('start_date', '<=', record.end_date),
                ('end_date', '>=', record.start_date),
            ])
            if overlapping_reports:
                raise ValidationError(
                    _("The date range overlaps with another report for the same employee.")
                )

    def action_fetch_tasks(self):
        for report in self:
            # Remove existing lines from tasks
            report.detail_report_ids.filtered(lambda r: r.task_id).unlink()

            tasks = self.env['project.task'].search([
                ('user_ids', 'in', report.employee_id.user_id.id),
                ('date_deadline', '>=', report.start_date),
                ('date_deadline', '<=', report.end_date),
                ('state', '=', '1_done'),
            ])
            
            for task in tasks:
                self.env['planning.employee.monthly.report.detail'].create({
                    'report_id': report.id,
                    'task_id': task.id,
                    'major_activity': task.name or "Task",
                    'detail_activity': task.description or "",
                    'activity_type': 'planned',
                    'result': task.expected_result or '',
                })

                
class EmployeeMonthlyReportDetail(models.Model):
    _name = 'planning.employee.monthly.report.detail'
    _description = 'Employee Monthly Report Detail'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    
    
    report_id = fields.Many2one(
        'planning.employee.monthly.report',
        string="Report",
        required=True,
        tracking=True
    )
    major_activity = fields.Char(
        string="Major Activity",
        required=True,
        tracking=True
    )
    detail_activity = fields.Html(
        string="Detail Activity",
        required=True,
    )
    
    activity_type = fields.Selection(
        string="Activity Type",
        selection=[
            ('planned', 'Planned'),
            ('unplanned', 'Unplanned'),
        ],
        required=True,
        tracking=True
    )
    
    result = fields.Html(
        string="Result",
        required=True,
    )
    
    ## link with project task if the task is planned
    task_id = fields.Many2one(
        'project.task',
        string="Task",
        tracking=True
    )
    
    
