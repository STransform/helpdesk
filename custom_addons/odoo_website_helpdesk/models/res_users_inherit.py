from odoo import models, fields, api
import logging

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
           user.has_group('odoo_website_helpdesk.helpdesk_hardware_finance') or \
           user.has_group('odoo_website_helpdesk.helpdesk_hardware_manager'):
           # Note: Manager/DCEO might overlap with Cloud Manager logic if they have both groups.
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
                        # We need to check if the user has the group. 
                        # Since user is just created, we might need to check standard lookups or if it was in vals.
                        # user.has_group() works on the record.
                        if user.has_group('odoo_website_helpdesk.group_external_user_portal'):
                            is_external = True
                    
                    # Only assign NID Customer group if NOT External User
                    if not is_external:
                        user.write({'groups_id': [(4, group_nid.id)]})
        return users

