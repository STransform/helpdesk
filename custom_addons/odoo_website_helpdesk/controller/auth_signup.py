from odoo.addons.web_login_styles.controllers.main import Home as LoginHome
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.http import request
from odoo.exceptions import UserError
from odoo import http
import logging

_logger = logging.getLogger(__name__)


class AuthSignupHomeInherit(AuthSignupHome, LoginHome):

    def _login_redirect(self, uid, redirect=None):
        """ Fix Odoo 18 UID issue and handle redirection. """
        if isinstance(uid, dict):
            uid = uid.get('uid')
            
        _logger.info(f"LOGIN REDIRECT: uid={uid}, redirect={redirect}")
        return super(AuthSignupHomeInherit, self)._login_redirect(uid, redirect=redirect)

    def _signup_with_values(self, token, values):
        # values usually only contains login, name, password (filtered by do_signup)
        # We must fetch extra fields from request.params
        kw = request.params
        
        _logger.info(f"SIGNUP DEBUG: request.params keys: {list(kw.keys())}")
        _logger.info(f"SIGNUP DEBUG: support_type from params: {kw.get('support_type')}")
        
        if token:
            # token → existing invitation → just update the partner
            partner = request.env['res.partner']._signup_retrieve_partner(token, check_validity=True, raise_exception=True)
            partner.sudo().write({
                'location_id': kw.get('location_id') and int(kw.get('location_id')),
                'username': kw.get('username'),
                'bank_account': kw.get('bank_account'),
                'kit_number': kw.get('kit_number'),
                'any_desk_address': kw.get('any_desk_address'),
                'kit_type_id': kw.get('kit_type_id') and int(kw.get('kit_type_id')),
                'support_type': kw.get('support_type'),
            })
        else:
            # brand new user → create partner first
            # We update 'values' because super()._signup_with_values might use them to create the partner/user
            kw = request.params
            values.update({
                'location_id': kw.get('location_id') and int(kw.get('location_id')),
                'username': kw.get('username'),
                'bank_account': kw.get('bank_account'),
                'kit_number': kw.get('kit_number'),
                'any_desk_address': kw.get('any_desk_address'),
                'kit_type_id': kw.get('kit_type_id') and int(kw.get('kit_type_id')),
                'support_type': kw.get('support_type'),
            })
            # let the original method create the user + partner
            super(AuthSignupHomeInherit, self)._signup_with_values(token, values)

    @http.route('/web/signup', type='http', auth='public', website=True, sitemap=False)
    def web_auth_signup(self, *args, **kw):
        response = super(AuthSignupHomeInherit, self).web_auth_signup(*args, **kw)

        # If the user just signed up successfully → save extra fields in session
        # so the helpdesk form can pre-fill them
        if request.session.uid:
            partner = request.env.user.partner_id
            
            # SAFETY NET: Explicitly write support_type if not saved yet
            support_type = kw.get('support_type')
            _logger.info(f"SIGNUP DEBUG: After signup - partner.support_type: {partner.support_type}, kw support_type: {support_type}")
            if support_type and partner.support_type != support_type:
                _logger.info(f"SIGNUP DEBUG: Writing support_type {support_type} to partner {partner.id}")
                partner.sudo().write({'support_type': support_type})
                _logger.info(f"SIGNUP DEBUG: After write - partner.support_type: {partner.support_type}")

            request.session.update({
                'helpdesk_prefill': {
                    'location_id': str(partner.location_id.id) if partner.location_id else '',
                    'username': partner.username or '',
                    'bank_account': partner.bank_account or '',
                    'kit_number': partner.kit_number or '',
                    'any_desk_address': partner.any_desk_address or '',
                    'kit_type_id': str(partner.kit_type_id.id) if partner.kit_type_id else '',
                }
            })
        return response