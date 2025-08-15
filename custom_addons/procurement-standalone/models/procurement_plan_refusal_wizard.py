from odoo import models, fields, api, _

class RefusalWizard(models.TransientModel):
    _name = 'procurement.plan.refusal.wizard'
    _description = 'Generic Refusal Wizard'

    refusal_reason = fields.Text(string="Reason for Refusal", required=True)

    @api.model
    def default_get(self, fields_list):
        """Automatically get the active model and record ID"""
        res = super(RefusalWizard, self).default_get(fields_list)
        return res  # No need to add res_model and res_id here

    @api.model
    def create(self, vals):
        """Override create to apply the refusal logic before saving"""
        record = super(RefusalWizard, self).create(vals)

        # Fetch model and record ID from context
        res_model = self.env.context.get('active_model')
        res_id = self.env.context.get('active_id')

        if res_model and res_id:
            related_record = self.env[res_model].browse(res_id)

            # Ensure the model has the required fields
            if hasattr(related_record, 'state') and hasattr(related_record, 'refusal_reason'):
                related_record.sudo().write({
                    'state': 'rejected',
                    'refusal_reason': record.refusal_reason,
                })

                # Send notification if the model has a 'send_notification' method
                if hasattr(related_record, 'send_notification'):
                    title = _("Request Refused")
                    message = _(f"The request for {related_record.display_name} has been refused.")
                    user = related_record.create_uid
                    related_record.send_notification(
                        message=message,
                        user=user,
                        title=title,
                        model=res_model,
                        res_id=res_id
                    )
                    record.env.user.notify_danger(title=title, message=message)

        return record
