from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class DepartmentMonthlyReport(models.Model):
    _name = 'planning.department.monthly.report'
    _description = 'Department Monthly Report'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'year desc, start_date desc, department_id'
    _rec_name = 'department_id'

    def _get_list_of_year(self):
        current_year = fields.Date.today().year
        return [(str(y), str(y)) for y in range(current_year - 2, current_year + 5)]

    department_id = fields.Many2one(
        'hr.department',
        string="Department",
        required=True,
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

    year = fields.Selection(
        selection=_get_list_of_year,
        string="Year",
        required=True,
        tracking=True
    )

    detail_report_ids = fields.One2many(
        'planning.department.monthly.report.detail',
        'report_id',
        string="Detail Reports",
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
    
    available_department_ids = fields.Many2many(
        'hr.department',
        string="Available Departments",
        compute="_compute_available_departments",
        store=False
    )
    
    is_department_manager = fields.Boolean(
        string="Is Manager",
        compute="_compute_is_department_manager",
        store=False,
        tracking=True
    )
    
    directorate_report_id = fields.Many2one(
        'planning.directorate.monthly.report',
        string="Directorate Report",
        ondelete='set null'
    )
    
    @api.depends('department_id','create_uid')
    def _compute_available_departments(self):
        for rec in self:
            departments = self.env['hr.department'].search([
                ('manager_id.user_id', '=', self.env.uid)
            ])
            rec.available_department_ids = departments
    
    @api.depends('department_id','create_uid')       
    def _compute_is_department_manager(self):
        for rec in self:
            rec.is_department_manager = rec.department_id.manager_id.user_id == self.env.user

    # ------------------------------------------------------------
    # ACTIONS
    # ------------------------------------------------------------

    def action_submit(self):
        for rec in self:
            if rec.state != 'draft':
                raise ValidationError(_("You can only submit a report in Draft state."))
            if not rec.detail_report_ids:
                raise ValidationError(_("You cannot submit a department report without any detail lines."))
            rec.state = 'submitted'

    def action_approve(self):
        for rec in self:
            if rec.state != 'submitted':
                raise ValidationError(_("Only submitted reports can be approved."))
            rec.state = 'approved'

    def action_set_to_draft(self):
        for rec in self:
            if rec.state != 'rejected':
                raise ValidationError(_("Only rejected reports can be reset to draft."))
            rec.rejection_reason = False
            rec.state = 'draft'

    def action_reject(self):
        """Open wizard for rejection comment"""
        self.ensure_one()
        if self.state != 'submitted':
            raise ValidationError(_("Only submitted reports can be rejected."))

        return {
            'type': 'ir.actions.act_window',
            'name': _('Reject Report'),
            'res_model': 'department.monthly.report.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_report_id': self.id},
        }

    def action_fetch_employee_reports(self):
        for report in self:
            if report.state != 'draft':
                raise ValidationError(_("You can only generate detail lines in Draft state."))

            # Clear previous lines to avoid duplicates
            report.detail_report_ids.unlink()

            # Fetch employee reports
            employee_reports = self.env['planning.employee.monthly.report'].search([
                ('department_id', '=', report.department_id.id),
                ('state', '=', 'approved'),
                ('start_date', '>=', report.start_date),
                ('end_date', '<=', report.end_date),
            ])

            if not employee_reports:
                raise ValidationError(_("No approved employee reports found for this department and period."))

            for emp_report in employee_reports:
                for detail in emp_report.detail_report_ids:
                    self.env['planning.department.monthly.report.detail'].create({
                        'report_id': report.id,
                        'employee_id': emp_report.employee_id.id,
                        'employee_report_id': emp_report.id,
                        'major_activity': detail.major_activity,
                        'detail_activity': detail.detail_activity,
                        'activity_type': detail.activity_type,
                        'result': detail.result,
                    })

    @api.constrains('start_date', 'end_date', 'year')
    def _check_dates(self):
        for rec in self:
            if rec.end_date < rec.start_date:
                raise ValidationError(_("End Date cannot be before Start Date."))
            if rec.start_date.year != int(rec.year) or rec.end_date.year != int(rec.year):
                raise ValidationError(_("Start Date and End Date must be within the selected year."))

            # Check for date overlaps with other reports for the same employee
            overlapping_reports = self.env['planning.department.monthly.report'].search([
                ('department_id', '=', rec.department_id.id),
                ('id', '!=', rec.id),  # Exclude the current rec
                ('start_date', '<=', rec.end_date),
                ('end_date', '>=', rec.start_date),
            ])
            if overlapping_reports:
                raise ValidationError(
                    _("The date range overlaps with another report for the same department.")
                )

class DepartmentMonthlyReportDetail(models.Model):
    _name = 'planning.department.monthly.report.detail'
    _description = 'Department Monthly Report Detail'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    report_id = fields.Many2one(
        'planning.department.monthly.report',
        string="Department Report",
        required=True,
        tracking=True
    )

    employee_id = fields.Many2one(
        'hr.employee',
        string="Employee",
        tracking=True
    )

    employee_report_id = fields.Many2one(
        'planning.employee.monthly.report',
        string="Employee Report",
        tracking=True
    )

    major_activity = fields.Char(
        string="Major Activity",
        required=True,
        tracking=True
    )
    detail_activity = fields.Html(
        string="Detail Activity",
        required=True
    )

    activity_type = fields.Selection(
        selection=[
            ('planned', 'Planned'),
            ('unplanned', 'Unplanned'),
        ],
        string="Activity Type",
        required=True,
        tracking=True
    )

    result = fields.Html(
        string="Result",
        required=True
    )
