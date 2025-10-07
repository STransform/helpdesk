from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class PlanningDirectorateMonthlyReport(models.Model):
    _name = 'planning.directorate.monthly.report'
    _description = 'Planning Directorate Monthly Report'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_date desc'

    def _get_list_of_year(self):
        current_year = fields.Date.today().year
        return [(str(y), str(y)) for y in range(current_year - 2, current_year + 5)]

    name = fields.Char(
        string="Report Name",
        compute="_compute_name",
        store=True,
        tracking=True
    )
    
    year = fields.Selection(
        selection=_get_list_of_year,
        string="Year",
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

    department_report_ids = fields.One2many(
        'planning.department.monthly.report',
        'directorate_report_id', 
        string="Department Monthly Reports",
        tracking=True
    )

    detail_ids = fields.One2many(
        'planning.directorate.monthly.report.detail',
        'report_id',
        string="Merged Detail Lines",
        tracking=True
    )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], default='draft', tracking=True)

    rejection_reason = fields.Text(
        string="Rejection Reason",
        readonly=True,
        tracking=True
    )
    
    is_editable = fields.Boolean(
        string="Is Editable",
        compute="_compute_is_editable",
        store=False,
        tracking=True
    )

    # ------------------------------------------------------------
    # COMPUTE
    # ------------------------------------------------------------
    
    @api.depends("create_uid","year","department_report_ids","state")
    def _compute_is_editable(self):
        for rec in self:
            rec.is_editable = rec.state == 'draft' and self.env.user.has_group('user_group.group_planning_directorate')
    
    @api.onchange("start_date","end_date","year")
    def _onchange_dates(self):
        if self.start_date and self.end_date:
            if self.start_date > self.end_date:
                raise ValidationError(_("Start Date must be before End Date."))
            if self.year:
                if self.start_date.year != int(self.year) or self.end_date.year != int(self.year):
                    raise ValidationError(_("Start Date and End Date must be in the selected year."))   
    
    @api.depends('start_date', 'end_date')
    def _compute_name(self):
        for rec in self:
            if rec.start_date and rec.end_date:
                rec.name = f"{self.env.company.name} Monthly Report from{rec.start_date} to {rec.end_date}"
            else:
                rec.name = f"{self.env.company.name} Monthly Report"


    # ------------------------------------------------------------
    # CONSTRAINTS
    # ------------------------------------------------------------

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for rec in self:
            if rec.start_date > rec.end_date:
                raise ValidationError(_("Start Date must be before End Date."))

            # Prevent overlap with existing reports
            overlap = self.search([
                ('id', '!=', rec.id),
                ('start_date', '<=', rec.end_date),
                ('end_date', '>=', rec.start_date),
            ])
            if overlap:
                raise ValidationError(
                    _("The date range overlaps with another Planning Directorate Monthly Report (%s - %s).") %
                    (overlap[0].start_date, overlap[0].end_date)
                )

    # ------------------------------------------------------------
    # ACTIONS
    # ------------------------------------------------------------

    def action_submit(self):
        for rec in self:
            if rec.state != 'draft':
                raise ValidationError(_("You can only submit a draft report."))
            if not rec.detail_ids:
                raise ValidationError(_("Cannot submit without merged details."))
            rec.state = 'submitted'

    def action_approve(self):
        for rec in self:
            if rec.state != 'submitted':
                raise ValidationError(_("Only submitted reports can be approved."))
            rec.state = 'approved'

    def action_reject(self):
        self.ensure_one()
        if self.state != 'submitted':
            raise ValidationError(_("Only submitted reports can be rejected."))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reject Monthly Report'),
            'res_model': 'planning.directorate.monthly.report.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_report_id': self.id},
        }

    def action_set_to_draft(self):
        for rec in self:
            if rec.state != 'rejected':
                raise ValidationError(_("Only rejected reports can be reset to draft."))
            rec.state = 'draft'

    def action_merge_department_reports(self):
        """Merge all approved department monthly reports for the selected period."""
        for report in self:
            if report.state != 'draft':
                raise ValidationError(_("You can only merge data in Draft state."))

            # Clear existing details and unlink department reports
            report.detail_ids.unlink()
            report.department_report_ids.write({'directorate_report_id': False})

            # Find all approved department monthly reports in the period
            department_reports = self.env['planning.department.monthly.report'].search([
                ('state', '=', 'approved'),
                ('start_date', '>=', report.start_date),
                ('end_date', '<=', report.end_date),
            ])

            if not department_reports:
                raise ValidationError(_("No approved department monthly reports found for the selected period."))

            # Link department reports to this directorate report
            department_reports.write({'directorate_report_id': report.id})

            # Merge all their details
            for dept_report in department_reports:
                for detail in dept_report.detail_report_ids:
                    self.env['planning.directorate.monthly.report.detail'].create({
                        'report_id': report.id,
                        'department_id': dept_report.department_id.id,
                        'employee_id': detail.employee_id.id,
                        'major_activity': detail.major_activity,
                        'detail_activity': detail.detail_activity,
                        'activity_type': detail.activity_type,
                        'result': detail.result,
                    })

class PlanningDirectorateMonthlyReportDetail(models.Model):
    _name = 'planning.directorate.monthly.report.detail'
    _description = 'Planning Directorate Monthly Report Detail'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    report_id = fields.Many2one(
        'planning.directorate.monthly.report',
        string="Directorate Report",
        required=True,
        ondelete='cascade'
    )

    department_id = fields.Many2one(
        'hr.department',
        string="Department",
        required=True
    )

    employee_id = fields.Many2one(
        'hr.employee',
        string="Employee"
    )

    major_activity = fields.Char(
        string="Major Activity",
        required=True
    )

    detail_activity = fields.Html(
        string="Detail Activity",
        required=True
    )

    activity_type = fields.Selection([
        ('planned', 'Planned'),
        ('unplanned', 'Unplanned'),
    ], string="Activity Type", required=True)

    result = fields.Html(
        string="Result",
        required=True
    )
    
    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
