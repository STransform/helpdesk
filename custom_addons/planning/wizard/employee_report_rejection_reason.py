from odoo import models, fields, api, _

class EmployeeMonthlyReportRejectWizard(models.TransientModel):
    _name = 'employee.monthly.report.reject.wizard'
    _description = 'Rejection Wizard for Employee Report'

    report_id = fields.Many2one(
        'planning.employee.monthly.report',
        string="Report",
        required=True
    )
    rejection_reason = fields.Text(
        string="Reason for Rejection",
        required=True
    )

    def action_confirm_reject(self):
        self.ensure_one()
        report = self.report_id
        report.write({
            'state': 'rejected',
            'rejection_reason': self.rejection_reason
        })
        return {'type': 'ir.actions.act_window_close'}
