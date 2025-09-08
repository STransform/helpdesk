from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class HRQuarterPlanRejectWizard(models.TransientModel):
    _name = 'planning.hr.quarter.plan.reject.wizard'
    _description = 'Reject HR Quarter Plan Wizard'

    rejection_reason = fields.Text(string="Rejection Reason", required=True)

    def action_confirm_rejection(self):
        self.ensure_one()
        quarter_plan = self.env['planning.hr.quarter.plan'].browse(self._context.get('active_id'))
        if not quarter_plan:
            raise ValidationError(_("No Quarter Plan found to reject."))

        user = self.env.user
        if user.has_group('user_group.group_planning_director'):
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
        title = "Quarter Plan Rejected"
        hr_user = self.env.ref('user_group.group_hr_director').users

        for user in hr_user:
            quarter_plan.send_notification(
                message=message,
                user=user,
                title=title,
                model=quarter_plan._name,
                res_id=quarter_plan.id
            )
            user.notify_warning(title=title, message=message)

        self.env.user.notify_success(message="Plan rejected successfully")
