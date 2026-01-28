from odoo import api, fields, models, _

class ExternalUserSyncWizard(models.TransientModel):
    _name = 'external.user.sync.wizard'
    _description = 'Sync Users from External System'

    sync_log = fields.Text(string="Sync Log", readonly=True)
    
    def action_sync_users(self):
        self.ensure_one()
        
        # Call the logic on res.users
        log_lines = self.env['res.users'].sync_external_users()
        
        joined_log = '\n'.join(log_lines)
        self.sync_log = joined_log
        
        # Check for error keywords
        if "Error" in joined_log or "Failed" in joined_log:
             # If error, keep wizard open to show log
             return {
                'type': 'ir.actions.act_window',
                'res_model': 'external.user.sync.wizard',
                'res_id': self.id,
                'view_mode': 'form',
                'target': 'new',
            }
        
        # If success, close and show rainbow man
        return {
            'type': 'ir.actions.act_window_close',
            'effect': {
                'fadeout': 'slow',
                'message': _('User Sync Successful!'),
                'type': 'rainbow_man',
            }
        }
