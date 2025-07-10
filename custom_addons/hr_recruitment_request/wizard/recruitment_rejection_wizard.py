from odoo import models, fields, api,_
from odoo.exceptions import UserError

class RecruitmentRejectionWizard(models.TransientModel):
    _name = 'recruitment.rejection.wizard'
    _description = 'Recruitment Rejection Wizard'

    refusal_reason = fields.Text(string="Reason for Refusal", required=True)

    def action_confirm(self):
        request_id = self.env.context.get('active_id')
        request = self.env['hr.recruitments'].browse(request_id)
        if not request:
            raise UserError(_("Request not found."))
        if not self.refusal_reason:
            raise UserError(_("Please provide a rejection reason."))

        approver = self.env.context.get('approver')
        if approver == 'hr_director':
            request.write({
                'state_by_hr_director': 'refused',
                'refusal_reason_by_hr_director': self.refusal_reason,
            })
        elif approver == 'dceo':
            request.write({
                'state_by_dceo': 'refused',
                'refusal_reason_by_dceo': self.refusal_reason,
            })
        elif approver == 'ceo':
            request.write({
                'state_by_ceo': 'refused',
                'refusal_reason_by_ceo': self.refusal_reason,
            })

        request._compute_combined_state()
        # title = "Recruitment Request Rejected"
        # message = f"Your Recruitment Request has been rejected by {approver.replace('_', ' ').title()}."
        # request.send_notification(message, request.created_by, title, model=request._name, res_id=request.id)
        # request.created_by.notify_info(title=title, message=message)