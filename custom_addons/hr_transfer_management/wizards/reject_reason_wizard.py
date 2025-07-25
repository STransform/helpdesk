from odoo import models, fields, _

class RejectReasonWizard(models.TransientModel):
    _name = 'reject.reason.wizard'
    _description = 'Reject Reason Wizard'

    reason = fields.Text(string='Rejection Reason', required=True)
    transfer_model = fields.Char(string='Transfer Model')
    transfer_id = fields.Integer(string='Transfer ID')

    def action_confirm_reject(self):
        self.ensure_one()
        if self.transfer_model == 'hr.employee.transfer':
            transfer = self.env['hr.employee.transfer'].browse(self.transfer_id)
        elif self.transfer_model == 'hr.department.transfer':
            transfer = self.env['hr.department.transfer'].browse(self.transfer_id)
        else:
            return
        transfer.write({
            'state': 'rejected',
            'rejection_reason': self.reason,
        })
        transfer.message_post(body=_('Request rejected. Reason: %s') % self.reason)