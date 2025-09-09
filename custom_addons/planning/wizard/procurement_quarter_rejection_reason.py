from odoo import models, fields, _
from odoo.exceptions import ValidationError

class ProcurementQuarterPlanRejectWizard(models.TransientModel):
    _name = 'planning.procurement.quarter.plan.reject.wizard'
    _description = 'Reject Procurement Quarter Plan Wizard'

    rejection_reason = fields.Text(string="Rejection Reason", required=True)

    def action_confirm_rejection(self):
        self.ensure_one()
        quarter_plan = self.env['planning.procurement.quarter.plan'].browse(self._context.get('active_id'))
        if not quarter_plan:
            raise ValidationError(_("No Procurement Quarter Plan found to reject."))

        user = self.env.user
        # planning directorate rejection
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

        # Send notification to procurement users
        message = f"The {quarter_plan.year} {quarter_plan.quarter} procurement plan has been rejected. Reason: {self.rejection_reason}"
        title = "Procurement Quarter Plan Rejected"
        procurement_users = self.env.ref('user_group.group_procurement').users

        for user in procurement_users:
            quarter_plan.send_notification(
                message=message,
                user=user,
                title=title,
                model=quarter_plan._name,
                res_id=quarter_plan.id
            )
            user.notify_warning(title=title, message=message)

        self.env.user.notify_success(message="Procurement plan rejected successfully")
