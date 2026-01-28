from odoo import models, fields, api, _
import logging
import xmlrpc.client

_logger = logging.getLogger(__name__)

class ResUsers(models.Model):
    _inherit = 'res.users'

    def _login_redirect(self, uid, redirect=None):
        user = self.browse(uid)

        # 1. Software Support Redirection
        if user.has_group('odoo_website_helpdesk.helpdesk_software_manager') or \
           user.has_group('odoo_website_helpdesk.helpdesk_software_scrum_master') or \
           user.has_group('odoo_website_helpdesk.helpdesk_software_developer'):
            return '/web#action=odoo_website_helpdesk.action_software_portal_dashboard'

        # 2. Cloud Support Redirection
        if user.has_group('odoo_website_helpdesk.helpdesk_cloud_engineer') or \
           user.has_group('odoo_website_helpdesk.helpdesk_cloud_finance') or \
           user.has_group('odoo_website_helpdesk.helpdesk_cloud_manager') or \
           user.has_group('odoo_website_helpdesk.helpdesk_ceo'):
            return '/web#action=odoo_website_helpdesk.action_cloud_portal_dashboard'
            
        # 3. Hardware Support Redirection
        if user.has_group('odoo_website_helpdesk.helpdesk_hardware_sales') or \
           user.has_group('odoo_website_helpdesk.helpdesk_hardware_maintenance') or \
           user.has_group('odoo_website_helpdesk.helpdesk_hardware_manager'):
           # The order matters. If DCEO has both, first match wins.
            return '/web#action=odoo_website_helpdesk.action_hardware_portal_dashboard'
        
        return super(ResUsers, self)._login_redirect(uid, redirect)

    @api.model_create_multi
    def create(self, vals_list):
        users = super(ResUsers, self).create(vals_list)
        
        group_nid = self.env.ref('odoo_website_helpdesk.group_nid_customer', raise_if_not_found=False)
        group_external = self.env.ref('odoo_website_helpdesk.group_external_user_portal', raise_if_not_found=False)
        
        if group_nid:
            for user in users:
                # If user is a portal user (share=True)
                if user.share:
                    # Check if user ALREADY has external group (e.g. assigned during creation by Admin)
                    is_external = False
                    if group_external:
                        # to check if the user has the group. 
                        # user.has_group() works on the record.
                        if user.has_group('odoo_website_helpdesk.group_external_user_portal'):
                            is_external = True
                    
                    # Only assign NID Customer group if NOT External User
                    if not is_external:
                        user.write({'groups_id': [(4, group_nid.id)]})
        return users

    @api.model
    def sync_external_users(self):
        """
        Sync users from external system.
        Can be called manually (via wizard) or automatically (via Cron).
        Returns a list of log messages.
        """
        log = []
        
        # 1. Get Credentials
        ICP = self.env['ir.config_parameter'].sudo()
        url = ICP.get_param('odoo_website_helpdesk.external_project_url')
        db = ICP.get_param('odoo_website_helpdesk.external_project_db')
        username = ICP.get_param('odoo_website_helpdesk.external_project_user')
        password = ICP.get_param('odoo_website_helpdesk.external_project_password')
        
        if not all([url, db, username, password]):
            msg = "Error: External connection not configured in Settings."
            log.append(msg)
            _logger.error(msg)
            return log

        try:
            # 2. Connect
            log.append(f"Connecting to {url}...")
            common = xmlrpc.client.ServerProxy('{}/xmlrpc/2/common'.format(url))
            uid = common.authenticate(db, username, password, {})
            
            if not uid:
                msg = "Error: Authentication Failed."
                log.append(msg)
                _logger.error(msg)
                return log
            
            models_rpc = xmlrpc.client.ServerProxy('{}/xmlrpc/2/object'.format(url))
            
            # 3. Fetch Remote Users
            log.append("Fetching remote users...")
            remote_users = models_rpc.execute_kw(db, uid, password, 'res.users', 'search_read', 
                                              [[['active', '=', True]]], 
                                              {'fields': ['name', 'login', 'email', 'mobile', 'phone', 'active']})
            
            log.append(f"Found {len(remote_users)} remote users. Processing...")
            # or fallback if restricted.
            remote_ids = [r['id'] for r in remote_users]
            passwords_map = {}
            if remote_ids:
                try:
                    # Check if password_crypt field exists on remote system
                    fields_info = models_rpc.execute_kw(db, uid, password, 'res.users', 'fields_get', 
                                                      [['password_crypt']], {'attributes': ['string']})
                    
                    if 'password_crypt' in fields_info:
                        # Request only password_crypt
                        pwd_data = models_rpc.execute_kw(db, uid, password, 'res.users', 'read', 
                                                      [remote_ids], 
                                                      {'fields': ['password_crypt']})
                        for p in pwd_data:
                            passwords_map[p['id']] = p.get('password_crypt')
                    else:
                         log.append("Info: Remote system does not support password sync ('password_crypt' missing).")
                except Exception as e:
                    _logger.warning(f"Could not fetch passwords from external system: {e}")
                    log.append("Warning: Could not sync passwords (access restricted or error). Using default.")

            created_count = 0
            skipped_count = 0
            
            for r_user in remote_users:
                login = r_user.get('login')
                if not login:
                    continue
                
                # Check if exists locally
                local_user = self.env['res.users'].sudo().search([('login', '=', login)], limit=1)
                
                if local_user:
                    skipped_count += 1
                else:
                    try:
                        # Determine password to use
                        remote_pwd = passwords_map.get(r_user['id'])
                        vals = {
                            'name': r_user.get('name'),
                            'login': login,
                            'email': r_user.get('email') or login,
                            'mobile': r_user.get('mobile'),
                            'phone': r_user.get('phone'),
                            'active': True,
                            'groups_id': [(4, self.env.ref('base.group_user').id)],
                        }
                        
                        if remote_pwd:
                            vals['password_crypt'] = remote_pwd
                        else:
                            vals['password'] = 'password123'

                        self.env['res.users'].sudo().create(vals)
                        created_count += 1
                        log.append(f"Created: {login}")
                    except Exception as e:
                        err_msg = f"Error creating {login}: {str(e)}"
                        log.append(err_msg)
                        _logger.error(err_msg)
            
            log.append(f"Sync Complete. Created: {created_count}, Skipped: {skipped_count}")
            
        except Exception as e:
            msg = f"Critical Error in Sync: {str(e)}"
            log.append(msg)
            _logger.exception(msg)
            
        return log

    @api.model
    def action_open_external_system(self):
        """
        Action to open the external system URL.
        """
        # Fetch URL from Config Parameters
        url = self.env['ir.config_parameter'].sudo().get_param('odoo_website_helpdesk.external_project_url')
        if not url:
            from odoo.exceptions import UserError
            raise UserError(_("External System URL is not configured in Settings."))
            
        # Return URL Action
        return {
            'type': 'ir.actions.act_url',
            'url': url,
            'target': 'new',
        }
