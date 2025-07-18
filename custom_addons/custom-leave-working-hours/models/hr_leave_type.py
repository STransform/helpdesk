from odoo import fields, models, api
from datetime import datetime, time
class HrLeaveType(models.Model):
    _inherit = 'hr.leave.type'

    custom_calendar_id = fields.Many2one(
        'resource.calendar',
        string='Custom Working Hours',
        help="Optional working hours calendar for this time off type. "
             "If set, it will be used for time off computation instead of the employee's contract."
    )

class HrLeave(models.Model):
    _inherit = 'hr.leave'

    HOURS_PER_DAY = 8

    def _get_duration(self, date_from, date_to, employee):
        """Override to compute duration (in days and hours) using custom or employee calendar."""
        self.ensure_one()

        calendar = self.holiday_status_id.custom_calendar_id or \
                   employee.resource_calendar_id or \
                   self.env.company.resource_calendar_id

        # Calculate number of hours
        hours = calendar.get_work_hours_count(
            date_from,
            date_to,
            compute_leaves=True
        )

        # Get a full day’s worth of hours to normalize to days
        full_day_hours = calendar.get_work_hours_count(
            datetime.combine(date_from.date(), time.min),
            datetime.combine(date_from.date(), time.max),
            compute_leaves=False
        )

        # Avoid division by zero
        hours_per_day = full_day_hours or self.HOURS_PER_DAY

        days = 0.5 if self.request_unit_half else hours / hours_per_day

        return {
            'days': days,
            'hours': hours
        }