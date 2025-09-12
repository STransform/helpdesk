from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class StrategicPlanRejectWizard(models.TransientModel):
    _name = 'planning.strategic.plan.reject.wizard'
    _description = 'Reject Strategic Plan Wizard'

    rejection_reason = fields.Text(string="Rejection Reason", required=True)

    def action_confirm_rejection(self):
        self.ensure_one()
        strategic_plan = self.env['planning.strategic.plan'].browse(self._context.get('active_id'))
        if not strategic_plan:
            raise ValidationError(_("No Strategic Plan found to reject."))

        user = self.env.user
        if user.has_group('user_group.group_planning_directorate') or user.has_group('user_group.group_ceo'):
            strategic_plan.write({
                'state': 'rejected',
                'rejection_reason': self.rejection_reason,
            })
        else:
            raise ValidationError(_("You don't have permission to reject the Plan."))

        # Send notification
        message = f"The Strategic Annual Plan for {strategic_plan.year} has been rejected. Reason: {self.rejection_reason}"
        title = "Strategic Plan Rejected"
        planning_user = self.env.ref('user_group.group_planning_directorate').users

        for user in planning_user:
            strategic_plan.send_notification(
                message=message,
                user=user,
                title=title,
                model=strategic_plan._name,
                res_id=strategic_plan.id
            )
            user.notify_warning(title=title, message=message)

        self.env.user.notify_success(message="Strategic plan rejected successfully")
