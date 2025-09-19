from odoo import models, fields, api

class RefusalWizard(models.TransientModel):
    _name = 'store.to.store.voucher.refusal.wizard'
    _description = 'Generic Refusal Wizard'

    refusal_reason = fields.Text(string="Reason for Refusal", required=True)

    def action_confirm(self):
        res_model = self.env.context.get('active_model')
        res_id = self.env.context.get('active_id')
        if res_model and res_id:
            related_record = self.env[res_model].browse(res_id)
            if related_record:
                if self.env.context.get('is_director'):
                    related_record.write({
                        'state_by_director': 'refused',
                        'refusal_reason_director': self.refusal_reason,
                    })
                elif self.env.context.get('is_store_head'):
                    related_record.write({
                        'state_by_store_head': 'refused',
                        'refusal_reason_store_head': self.refusal_reason,
                    })
        return {'type': 'ir.actions.act_window_close'}