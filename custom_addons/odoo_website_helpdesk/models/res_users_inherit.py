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
        
        return super(ResUsers, self)._login_redirect(uid, redirect)
