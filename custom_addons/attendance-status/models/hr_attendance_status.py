from odoo import models, fields, api
from datetime import datetime, time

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

            # --- Parse check-in threshold ---
            check_in_str = str(company.attendance_check_in_threshold or "08:45")
            check_out_str = str(company.attendance_check_out_threshold or "17:00")

            try:
                in_hour, in_minute = map(int, check_in_str.split(':'))
                out_hour, out_minute = map(int, check_out_str.split(':'))
                check_in_threshold = time(in_hour, in_minute)
                check_out_threshold = time(out_hour, out_minute)
            except Exception:
                # fallback for float-based thresholds
                check_in_val = float(company.attendance_check_in_threshold or 8.5)
                check_out_val = float(company.attendance_check_out_threshold or 17.0)
                check_in_threshold = time(int(check_in_val), int((check_in_val % 1) * 60))
                check_out_threshold = time(int(check_out_val), int((check_out_val % 1) * 60))

            check_in_time = rec.check_in.time()
            check_out_time = rec.check_out.time() if rec.check_out else None

            # --- Compute lateness ---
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
