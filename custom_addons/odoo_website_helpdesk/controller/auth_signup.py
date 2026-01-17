# -*- coding: utf-8 -*-
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.addons.web_login_styles.controllers.main import Home as LoginHome
from odoo.http import request
from odoo import http
import logging

_logger = logging.getLogger(__name__)


class AuthSignupHomeInherit(AuthSignupHome, LoginHome):

    def _login_redirect(self, uid, redirect=None):
        if not uid:
            return super(AuthSignupHomeInherit, self)._login_redirect(uid, redirect)

        user = request.env['res.users'].sudo().browse(uid)
        if not user.exists():
            return super(AuthSignupHomeInherit, self)._login_redirect(uid, redirect)

        # Check if user belongs to any Cloud internal group
        is_cloud_internal = user.has_group('odoo_website_helpdesk.helpdesk_cloud_engineer') or \
                            user.has_group('odoo_website_helpdesk.helpdesk_cloud_finance') or \
                            user.has_group('odoo_website_helpdesk.helpdesk_cloud_manager')

        # 1a. Internal cloud staff → redirect to Cloud Dashboard in backend
        if is_cloud_internal:
            return '/web#action=odoo_website_helpdesk.action_cloud_portal_dashboard'
        is_hardware_internal = user.has_group('odoo_website_helpdesk.helpdesk_hardware_sales') or \
                               user.has_group('odoo_website_helpdesk.helpdesk_hardware_maintenance') or \
                               user.has_group('odoo_website_helpdesk.helpdesk_hardware_manager')

        if is_hardware_internal:
            return '/web#action=odoo_website_helpdesk.action_hardware_portal_dashboard'

        # 1b. Internal software staff → redirect to Software Dashboard in backend
        is_software_internal =user.has_group('odoo_website_helpdesk.helpdesk_support_team') or \
                               user.has_group('odoo_website_helpdesk.helpdesk_subcontractor') or \
                               user.has_group('odoo_website_helpdesk.helpdesk_change_management')

        if is_software_internal:
            return '/web#action=odoo_website_helpdesk.action_software_portal_dashboard'

        # Check if user is a portal user (external customer)
        # Portal users have base.group_portal but NOT base.group_user
        is_portal_user = user.has_group('base.group_portal') and not user.has_group('base.group_user')
        
        # All portal users (NID, Cloud, Software, Hardware) → redirect to home page
        if is_portal_user:
            return '/'

        # All other users → default Odoo behavior
        return super(AuthSignupHomeInherit, self)._login_redirect(uid, redirect)

    def _signup_with_values(self, token, values):
        """
        Standard signup with only basic values.
        """
        super(AuthSignupHomeInherit, self)._signup_with_values(token, values)

    @http.route('/web/signup', type='http', auth='public', website=True, sitemap=False)
    def web_auth_signup(self, *args, **kw):
        """
        Final step after successful signup.
        """
        return super(AuthSignupHomeInherit, self).web_auth_signup(*args, **kw)