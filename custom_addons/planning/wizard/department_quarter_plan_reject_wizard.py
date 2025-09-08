from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class DepartmentQuarterPlanRejectWizard(models.TransientModel):
    _name = 'planning.department.quarter.plan.reject.wizard'
    _description = 'Reject Department Quarter Plan Wizard'

    rejection_reason = fields.Text(string="Rejection Reason", required=True)

    def action_confirm_rejection(self):
        self.ensure_one()
        quarter_plan = self.env['planning.department.quarter.plan'].browse(self._context.get('active_id'))
        if not quarter_plan:
            raise ValidationError(_("No Quarter Plan found to reject."))

        user = self.env.user
        if user.has_group('user_group.group_planning_directorate'):
            quarter_plan.write({
                'state': 'rejected',
                'rejection_reason_planning': self.rejection_reason,
            })
        elif user.has_group('user_group.group_ceo'):
            quarter_plan.write({
                'state': 'rejected',
                'rejection_reason_ceo': self.rejection_reason,
            })
        else:
            raise ValidationError(_("You don't have permission to reject the Plan."))

        # Send notification
        message = f"The {quarter_plan.year} {quarter_plan.quarter} plan has been rejected. Reason: {self.rejection_reason}"
        title = "Department Quarter Plan Rejected"
        dept_user = quarter_plan.department_id.manager_id.user_id if quarter_plan.department_id.manager_id else None

        if dept_user:
            quarter_plan.send_notification(
                message=message,
                user=dept_user,
                title=title,
                model=quarter_plan._name,
                res_id=quarter_plan.id
            )
            dept_user.notify_warning(title=title, message=message)

        self.env.user.notify_success(message="Plan rejected successfully")
