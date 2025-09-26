from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class RejectContractWizard(models.TransientModel):
    _name = 'wizard.reject.contract'
    _description = 'Reject Contract/Subcontract Wizard'

    rejection_reason = fields.Text(string="Rejection Reason", required=True)
    res_model = fields.Char(string="Model", default=lambda self: self.env.context.get('active_model'))
    res_id = fields.Integer(string="Record ID", default=lambda self: self.env.context.get('active_id'))

    def action_reject(self):
        self.ensure_one()
        if not self.res_model or not self.res_id:
            raise ValidationError(_("No valid record specified for rejection."))
        if self.res_model not in ['customer.contract', 'sub.contract']:
            raise ValidationError(_("This wizard can only be used for Contracts or Subcontracts."))
        
        record = self.env[self.res_model].browse(self.res_id)
        if not record.exists():
            raise ValidationError(_("The specified record does not exist."))
        
        if record.state not in ['submitted_legal', 'legal_approved']:
            raise ValidationError(_("You can only reject a %s in the 'Submitted for Legal Review' or 'Approved by Legal' state.") % record._description)
        
        record.state = 'rejected'
        record.rejection_reason = self.rejection_reason
        message = f"{record._description} {record.name} has been rejected. Reason: {self.rejection_reason}"
        title = f"{record._description} {record.name} Rejected"
        self.env.user.notify_success(message=f"{record._description} rejected successfully", title="Success")
        if record.responsible_uid:
            record.send_notification(message=message, user=record.responsible_uid, title=title, model=self.res_model, res_id=record.id)
        return {'type': 'ir.actions.act_window_close'}