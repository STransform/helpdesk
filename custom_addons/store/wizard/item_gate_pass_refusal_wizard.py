from odoo import models, fields, api, _
from odoo.exceptions import UserError


class RefusalWizard(models.TransientModel):
    _name = 'item.gate.pass.refusal.wizard'
    _description = 'Generic Refusal Wizard'

    refusal_reason = fields.Text(string="Reason for Refusal", required=True)

    def action_confirm(self):
        res_model = self.env.context.get('active_model')
        res_id = self.env.context.get('active_id')
        if res_model and res_id:
            related_record = self.env[res_model].browse(res_id)
            if related_record:
                if self.env.context.get('is_store_head'):
                    # Update the record with refusal details
                    related_record.write({
                        'state_by_store_head': 'refused',
                        'refusal_reason_store_head': self.refusal_reason,
                    })
                    # Send notification to create_uid after confirmation
                    title = "Gate Pass Request Refused"
                    message = f"Your request ({related_record.name}) has been refused. Reason: {self.refusal_reason}"
                    user = related_record.create_uid
                    related_record.send_notification(message, user, title, model=related_record._name, res_id=related_record.id)
                    user.notify_warning(title=title, message=message)
        return {'type': 'ir.actions.act_window_close'}