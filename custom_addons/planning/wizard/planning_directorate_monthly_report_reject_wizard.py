from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class PlanningDirectorateMonthlyReportRejectWizard(models.TransientModel):
    _name = 'planning.directorate.monthly.report.reject.wizard'
    _description = 'Reject Planning Directorate Monthly Report Wizard'

    report_id = fields.Many2one(
        'planning.directorate.monthly.report',
        string="Monthly Report",
        required=True,
        readonly=True
    )

    rejection_reason = fields.Text(
        string="Rejection Reason",
        required=True,
        help="Provide a reason for rejecting this monthly report."
    )

    def action_confirm_reject(self):
        """Set the report as rejected and store the reason."""
        self.ensure_one()
        report = self.report_id

        if report.state != 'submitted':
            raise ValidationError(_("Only submitted reports can be rejected."))

        report.write({
            'state': 'rejected',
            'rejection_reason': self.rejection_reason,
        })
