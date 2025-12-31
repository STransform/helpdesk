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

        # 1b. Internal software staff → redirect to Software Dashboard in backend
        is_software_internal = user.has_group('odoo_website_helpdesk.helpdesk_software_manager') or \
                               user.has_group('odoo_website_helpdesk.helpdesk_software_scrum_master') or \
                               user.has_group('odoo_website_helpdesk.helpdesk_software_developer')

        if is_software_internal:
            return '/web#action=odoo_website_helpdesk.action_software_portal_dashboard'

        # External portal cloud customers → go to My Tickets
        partner = user.partner_id
        if partner and partner.support_type == 'cloud':
            return '/'

        # All other users → default Odoo behavior
        return super(AuthSignupHomeInherit, self)._login_redirect(uid, redirect)

    def _signup_with_values(self, token, values):
        """
        Save extra fields during signup process (invitation or new user).
        """
        kw = request.params

        _logger.info("SIGNUP DEBUG: params keys: %s", list(kw.keys()))
        _logger.info("SIGNUP DEBUG: support_type from form: %s", kw.get('support_type'))

        if token:
            # Existing invitation: update the partner directly
            partner = request.env['res.partner']._signup_retrieve_partner(
                token, check_validity=True, raise_exception=True
            )
            partner.sudo().write({
                'location_id': kw.get('location_id') and int(kw.get('location_id') or 0) or False,
                'username': kw.get('username'),
                'bank_account': kw.get('bank_account'),
                'kit_number': kw.get('kit_number'),
                'any_desk_address': kw.get('any_desk_address'),
                'kit_type_id': kw.get('kit_type_id') and int(kw.get('kit_type_id') or 0) or False,
                'support_type': kw.get('support_type'),
            })
        else:
            # New user: inject values before creating user/partner
            values.update({
                'location_id': kw.get('location_id') and int(kw.get('location_id') or 0) or False,
                'username': kw.get('username'),
                'bank_account': kw.get('bank_account'),
                'kit_number': kw.get('kit_number'),
                'any_desk_address': kw.get('any_desk_address'),
                'kit_type_id': kw.get('kit_type_id') and int(kw.get('kit_type_id') or 0) or False,
                'support_type': kw.get('support_type'),
                'company_name': kw.get('company_name'),
                'project_type': kw.get('project_type'),
                'project_module_names': kw.get('project_module_names'),
            })
            super(AuthSignupHomeInherit, self)._signup_with_values(token, values)

    @http.route('/web/signup', type='http', auth='public', website=True, sitemap=False)
    def web_auth_signup(self, *args, **kw):
        """
        Final step after successful signup:
        - Ensure support_type and other fields are saved
        - Update session prefill
        - Redirect cloud users to their dashboard
        """
        response = super(AuthSignupHomeInherit, self).web_auth_signup(*args, **kw)

        # If signup failed or user not logged in → just return normal response
        if not request.session.uid:
            _logger.debug("Signup incomplete or failed — no redirect needed")
            return response

        user = request.env.user
        partner = user.partner_id

        if not partner:
            _logger.warning("Newly signed-up user has no partner — skipping custom logic")
            return response

        support_type = kw.get('support_type') or request.params.get('support_type')

        _logger.info("SIGNUP SUCCESS: User %s (ID: %s), Partner ID: %s", user.name, user.id, partner.id)
        _logger.info("Submitted support_type: %s | Current: %s", support_type, partner.support_type)

        # Prepare values to write
        write_vals = {}

        if support_type and partner.support_type != support_type:
            write_vals['support_type'] = support_type

        # Map form fields to partner fields
        field_mapping = {
            'location_id': 'location_id',
            'username': 'username',
            'bank_account': 'bank_account',
            'kit_number': 'kit_number',
            'any_desk_address': 'any_desk_address',
            'kit_type_id': 'kit_type_id',
            'company_name': 'company_name',
            'project_type': 'project_type',
            'project_module_names': 'project_module_names',
        }

        for form_key, partner_field in field_mapping.items():
            val = kw.get(form_key) or request.params.get(form_key)
            if val:
                if partner_field.endswith('_id'):
                    try:
                        val = int(val) if str(val).isdigit() else False
                    except (ValueError, TypeError):
                        val = False
                current_val = getattr(partner, partner_field)
                if hasattr(current_val, 'id'):
                    current_val = current_val.id
                if current_val != val:
                    write_vals[partner_field] = val

        # Write updates if any
        if write_vals:
            try:
                partner.sudo().write(write_vals)
                _logger.info("Partner %s updated with: %s", partner.id, write_vals)
            except Exception as e:
                _logger.error("Failed to update partner after signup: %s", e)

        # Update session for ticket form prefill
        request.session['helpdesk_prefill'] = {
            'location_id': str(partner.location_id.id) if partner.location_id else '',
            'username': partner.username or '',
            'bank_account': partner.bank_account or '',
            'kit_number': partner.kit_number or '',
            'any_desk_address': partner.any_desk_address or '',
            'kit_type_id': str(partner.kit_type_id.id) if partner.kit_type_id else '',
            'customer_name': partner.name or '',
            'email_from': partner.email or '',
            'phone': partner.phone or '',
        }

        return response