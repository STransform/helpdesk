
from odoo import models, fields, api
from odoo.exceptions import UserError
import requests

class SupersetConfigSettings(models.Model):
    _name = 'superset.config.settings'
    _description = 'Superset Config Settings'
    _rec_name = 'superset_site_url'

    superset_site_url = fields.Char("Superset Site URL", config_parameter='superset_embed.site_url')
    
    
    def action_test_connection(self):
        for record in self:
            if not record.superset_site_url:
                raise UserError("Please configure the Superset Site URL first.")

            try:
                response = requests.get(record.superset_site_url, timeout=5)
                if response.status_code == 200:
                    # Show success notification
                    return {
                        'type': 'ir.actions.client',
                        'tag': 'display_notification',
                        'params': {
                            'title': 'Connection Successful',
                            'message': f'Successfully connected to {record.superset_site_url}',
                            'type': 'success',
                            'sticky': False,
                        }
                    }
                else:
                    raise UserError(f"Connection failed. HTTP Status: {response.status_code}")
            except requests.exceptions.RequestException as e:
                raise UserError(f"Connection failed: {str(e)}")
