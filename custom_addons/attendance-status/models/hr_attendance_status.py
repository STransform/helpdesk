from odoo import models, fields, api
from datetime import datetime, time, timedelta

class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    status = fields.Selection([
        ('on_time', 'On Time'),
        ('late_in', 'Late In'),
        ('early_out', 'Early Out'),
        ('late_in_and_early_out', 'Late In and Early Out'),
    ], string='Status', compute='_compute_status', store=True)

    @api.depends('check_in', 'check_out')
    def _compute_status(self):
        for rec in self:
            if not rec.check_in:
                rec.status = False
                continue

            company = rec.employee_id.company_id or rec.env.company

            # Get threshold times
            check_in_threshold_hours = company.attendance_check_in_threshold or 8.5
            check_out_threshold_hours = company.attendance_check_out_threshold or 17.0

            check_in_threshold = time(
                int(check_in_threshold_hours),
                int((check_in_threshold_hours % 1) * 60)
            )
            check_out_threshold = time(
                int(check_out_threshold_hours),
                int((check_out_threshold_hours % 1) * 60)
            )

            check_in_time = rec.check_in.time()
            check_out_time = rec.check_out.time() if rec.check_out else None

            late_in = check_in_time > check_in_threshold
            early_out = (
                check_out_time and
                rec.check_out.date() == rec.check_in.date() and
                check_out_time < check_out_threshold
            )

            if late_in and early_out:
                rec.status = 'late_in_and_early_out'
            elif late_in:
                rec.status = 'late_in'
            elif early_out:
                rec.status = 'early_out'
            else:
                rec.status = 'on_time'

