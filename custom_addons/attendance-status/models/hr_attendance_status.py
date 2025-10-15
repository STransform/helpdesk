from odoo import models, fields, api
from datetime import time
from odoo.tools import float_to_time
import pytz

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

            # Get company
            company = rec.employee_id.company_id or self.env.company

            # Define thresholds (8.45 = 08:27, 17.0 = 17:00)
            check_in_threshold_hours = company.attendance_check_in_threshold or 8.45
            check_out_threshold_hours = company.attendance_check_out_threshold or 17.0

            try:
                # Convert float hours to time objects
                check_in_threshold = float_to_time(check_in_threshold_hours)
                check_out_threshold = float_to_time(check_out_threshold_hours)
            except Exception:
                rec.status = False
                continue

            # Convert check-in/check-out to EAT (UTC+3)
            tz = 'Africa/Nairobi'  # EAT timezone
            check_in_local = rec.check_in.astimezone(pytz.timezone(tz))
            check_out_local = rec.check_out.astimezone(pytz.timezone(tz)) if rec.check_out else None

            check_in_time = check_in_local.time()
            check_out_time = check_out_local.time() if check_out_local else None

            # Determine status
            late_in = check_in_time > check_in_threshold
            early_out = (
                check_out_time and
                check_out_local.date() == check_in_local.date() and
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