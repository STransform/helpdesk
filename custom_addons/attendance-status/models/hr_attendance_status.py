from odoo import models, fields, api
from datetime import time
import pytz
import logging

_logger = logging.getLogger(__name__)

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

            # Determine timezone
            user_tz = self.env.user.tz or 'UTC'
            tz = pytz.timezone(user_tz)

            # Convert check-in/out to local time
            check_in_local = pytz.UTC.localize(rec.check_in).astimezone(tz)
            check_in_time = check_in_local.time()

            check_out_time = None
            if rec.check_out:
                check_out_local = pytz.UTC.localize(rec.check_out).astimezone(tz)
                check_out_time = check_out_local.time()

            # --- Get threshold times ---
            check_in_val = float(company.attendance_check_in_threshold or 8.5)
            check_out_val = float(company.attendance_check_out_threshold or 17.0)
            check_in_threshold = time(int(check_in_val), int((check_in_val % 1) * 60))
            check_out_threshold = time(int(check_out_val), int((check_out_val % 1) * 60))


            # --- Compare ---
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

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records:
            rec._compute_status()
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'check_in' in vals or 'check_out' in vals:
            for rec in self:
                rec._compute_status()
        return res
