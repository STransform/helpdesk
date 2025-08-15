from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class RejectionReason(models.TransientModel):
    _name = 'wizard.per.diem.reject.request'
    _description = 'Rejection Reason'

    rejection_reason = fields.Text(string="Rejection Reason", required=True)

    def confirm_rejection(self):
        request_id = self.env.context.get('active_id')
        if not request_id:
            raise UserError(_("No request found."))
        request = self.env['per.diem.request'].browse(request_id)
        if not request:
            raise UserError(_("Request not found."))
        if not self.rejection_reason:
            raise UserError(_("Please provide a rejection reason."))
        request.rejection_reason = self.rejection_reason
        request.state = 'rejected'
        title = "Per Diem Request"
        message =  f"Your Per Diem Request to {request.from_department_id.name} has been rejected."
        if request.from_department_id.manager_id.user_id:
            request.send_notification(
                message=message,
                title=title,
                user=request.from_department_id.manager_id.user_id,
                model=request._name,
                res_id=request.id
                )
            request.from_department_id.manager_id.user_id.notify_info(title=title,message=message)
        
        request.env.user.notify_success(title="Success", message="Request Rejected Successfully")