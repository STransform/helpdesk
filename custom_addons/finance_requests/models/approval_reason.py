from odoo import models, fields, api, _
from odoo.exceptions import UserError


class ApprovalReason(models.TransientModel):
    _name = 'wizard.approve.request'
    _description = 'Approval Reason'

    request_sent_to = fields.Many2one('res.users', string="Request Sent To", required=True)

    def confirm_approval(self):
        request_id = self.env.context.get('active_id')
        if not request_id:
            raise UserError(_("No request found."))
        request = self.env['generic.request'].browse(request_id)
        if not request:
            raise UserError(_("Request not found."))
        if request.state != 'submitted':
            raise UserError(_("Only submitted requests can be approved."))
        if request.requested_to != self.env.user:
            raise UserError(_("Only the requested department manager can approve this request."))

        # Update the request with the approved state and `request_sent_to` user
        request.write({
            'state': 'approved',
            'request_sent_to': self.request_sent_to.id
        })

        # Notify requester
        message = f"Your {request.get_request_type(request.request_type)} Request has been approved by {request.env.user.name}."
        title = "Request Approved"
        request.requested_by.notify_success(message=message, title=title)
        request.send_notification(message=message, user=request.requested_by, title=title, model=request._name, res_id=request.id)

        # Notify the `request_sent_to` user
        forward_message = f"A {request.get_request_type(request.request_type)} Request from {request.requested_by.name} has been approved and forwarded to you for action."
        self.request_sent_to.notify_success(message=forward_message, title=title)
        request.send_notification(message=forward_message, user=self.request_sent_to, title=title, model=request._name, res_id=request.id)

        return {'type': 'ir.actions.act_window_close'}
