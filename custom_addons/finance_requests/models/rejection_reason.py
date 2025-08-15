from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class RejectionReason(models.TransientModel):
    _name = 'wizard.reject.request'
    _description = 'Rejection Reason'

    rejection_reason = fields.Text(string="Rejection Reason", required=True)

    def confirm_rejection(self):
        request_id = self.env.context.get('active_id')
        if not request_id:
            raise UserError(_("No request found."))
        request = self.env['generic.request'].browse(request_id)
        if not request:
            raise UserError(_("Request not found."))
        if not self.rejection_reason:
            raise UserError(_("Please provide a rejection reason."))
        request.write({'rejection_reason': self.rejection_reason, 'state': 'rejected'})
        request.env.user.notify_danger(message="Request Rejected", title="Rejected")
        request.send_notification(message="Your request has been rejected. Please contact the requester for more information.", user=request.requested_by, title="Request Rejected", model=request._name, res_id=request.id)
        return {'type': 'ir.actions.act_window_close'}