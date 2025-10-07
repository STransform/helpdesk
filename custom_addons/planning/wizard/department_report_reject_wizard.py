from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class DepartmentMonthlyReportRejectWizard(models.TransientModel):
    _name = 'department.monthly.report.reject.wizard'
    _description = 'Department Report Rejection Wizard'

    report_id = fields.Many2one(
        'planning.department.monthly.report',
        string="Report",
        required=True
    )

    rejection_reason = fields.Text(
        string="Rejection Reason",
        required=True
    )

    def action_confirm_reject(self):
        self.ensure_one()
        if not self.rejection_reason or self.rejection_reason.strip() == "":
            raise ValidationError(_("You must provide a rejection reason before rejecting the report."))

        report = self.report_id
        if report.state != 'submitted':
            raise ValidationError(_("Only submitted reports can be rejected."))

        report.write({
            'state': 'rejected',
            'rejection_reason': self.rejection_reason
        })
