from odoo import api, fields, models, _

class ExternalUserSyncWizard(models.TransientModel):
    _name = 'external.user.sync.wizard'
    _description = 'Sync Users from External System'

    sync_log = fields.Text(string="Sync Log", readonly=True)
    sync_complete = fields.Boolean(string="Sync Complete", default=False)
    
    def action_sync_users(self):
        self.ensure_one()
        
        # Call the logic on res.users
        log_lines = self.env['res.users'].sync_external_users()
        
        #To Add success/error header to log
        has_errors = any("Error" in line or "Failed" in line for line in log_lines)
        
        if has_errors:
            header = "=== SYNC COMPLETED WITH ERRORS ===\n"
        else:
            header = "=== SYNC COMPLETED SUCCESSFULLY ===\n"
        
        joined_log = header + '\n'.join(log_lines)
        self.sync_log = joined_log
        self.sync_complete = True
        
        # To Keep wizard open to show log
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'external.user.sync.wizard',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }
    
    def action_close_with_effect(self):
        """Close wizard with rainbow man effect"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window_close',
            'effect': {
                'fadeout': 'slow',
                'message': _('User Sync Successful!'),
                'type': 'rainbow_man',
            }
        }
