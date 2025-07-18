from odoo import models, api, fields
from datetime import datetime, time
import pytz

class HrLeaveType(models.Model):
    _inherit = 'hr.leave.type'

    custom_calendar_id = fields.Many2one(
        'resource.calendar',
        string='Custom Working Hours',
        help="Optional working hours calendar for this time off type. "
             "If set, it will override the employee’s default calendar."
    )

class HrLeave(models.Model):
    _inherit = 'hr.leave'

    def _get_durations(self, check_leave_type=True, resource_calendar=None, **kwargs):
        result = {}

        user_tz = self.env.user.tz or 'UTC'
        tz = pytz.timezone(user_tz)

        for leave in self:
            if not leave.request_date_from or not leave.request_date_to or not leave.employee_id:
                result[leave.id] = (0.0, 0.0)
                continue

            # Use custom calendar if defined
            calendar = (
                resource_calendar or
                leave.holiday_status_id.custom_calendar_id or
                leave.employee_id.resource_calendar_id or
                leave.employee_id.company_id.resource_calendar_id
            )

            if not calendar:
                result[leave.id] = (0.0, 0.0)
                continue

            dt_from = tz.localize(datetime.combine(leave.request_date_from, time.min))
            dt_to = tz.localize(datetime.combine(leave.request_date_to, time.max))

            # Total hours
            hours = calendar.get_work_hours_count(
                dt_from, dt_to,
                compute_leaves=not leave.holiday_status_id.include_public_holidays_in_duration
            )

            # Get full-day hours for that calendar
            today_hours = calendar.get_work_hours_count(
                tz.localize(datetime.combine(leave.request_date_from, time.min)),
                tz.localize(datetime.combine(leave.request_date_from, time.max)),
                compute_leaves=False
            ) or 8.0

            if leave.request_unit_half:
                days = 0.5
                hours = today_hours / 2.0
            elif leave.request_unit_hours:
                days = hours / 24.0
            else:
                days = hours / today_hours if today_hours else 0.0

            # Odoo core expects (days, hours)
            result[leave.id] = (round(days, 2), round(hours, 2))

        return result