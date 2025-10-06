from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class ApproveContractWizard(models.TransientModel):
    _name = 'wizard.approve.contract'
    _description = 'Approve Contract/Subcontract Wizard'

    comment = fields.Text(string="Approval Comment", required=True)
    res_model = fields.Char(string="Model", default=lambda self: self.env.context.get('active_model'))
    res_id = fields.Integer(string="Record ID", default=lambda self: self.env.context.get('active_id'))
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments')

    def action_approve(self):
        """Approve contract or subcontract based on current state and approver role"""
        self.ensure_one()

        if not self.res_model or not self.res_id:
            raise ValidationError(_("No valid record specified for approval."))

        if self.res_model not in ['customer.contract', 'sub.contract']:
            raise ValidationError(_("This wizard can only be used for Contracts or Subcontracts."))

        record = self.env[self.res_model].browse(self.res_id)
        if not record.exists():
            raise ValidationError(_("The specified record does not exist."))

        # Legal approval
        if record.state == 'submitted_legal':
            if not getattr(record, 'is_legal_checker', False):
                raise ValidationError(_("Only the assigned legal checker can approve this contract."))
            record.legal_person_comment = self.comment
            record.state = 'legal_approved'
            message = f"{record._description} {record.name} approved by Legal. Comment: {self.comment}"
            title = f"{record._description} {record.name} Legal Approval"

        # CEO approval
        elif record.state == 'legal_approved':
            if not getattr(record, 'is_ceo_approver', False):
                raise ValidationError(_("Only the CEO approver can approve this contract."))
            record.ceo_person_comment = self.comment
            record.state = 'ceo_approved'
            message = f"{record._description} {record.name} approved by CEO. Comment: {self.comment}"
            title = f"{record._description} {record.name} CEO Approval"

        else:
            raise ValidationError(_("Only contracts in 'Submitted for Legal Review' or 'Approved by Legal' can be approved."))

        # Notify the responsible user
        self.env.user.notify_success(message=f"{record._description} approved successfully", title="Success")
        if record.responsible_uid:
            record.send_notification(
                message=message,
                user=record.responsible_uid,
                title=title,
                model=self.res_model,
                res_id=record.id
            )

        return {'type': 'ir.actions.act_window_close'}
