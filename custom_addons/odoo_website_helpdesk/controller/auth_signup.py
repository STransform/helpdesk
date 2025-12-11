# -*- coding: utf-8 -*-
from odoo import http, _
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.http import request
from odoo.exceptions import UserError


class AuthSignupHomeInherit(AuthSignupHome):

    def _signup_with_values(self, token, values):
        # values already contains: login (email), name, password
        # we just add our extra fields to the partner
        if token:
            # token → existing invitation → just update the partner
            partner = request.env['res.partner']._signup_retrieve_partner(token, check_validity=True, raise_exception=True)
            partner.sudo().write({
                'location_id': values.get('location_id') and int(values.get('location_id')),
                'username': values.get('username'),
                'bank_account': values.get('bank_account'),
                'kit_number': values.get('kit_number'),
                'any_desk_address': values.get('any_desk_address'),
                'kit_type_id': values.get('kit_type_id') and int(values.get('kit_type_id')),
            })
        else:
            # brand new user → create partner first
            values.update({
                'location_id': values.get('location_id') and int(values.get('location_id')),
                'username': values.get('username'),
                'bank_account': values.get('bank_account'),
                'kit_number': values.get('kit_number'),
                'any_desk_address': values.get('any_desk_address'),
                'kit_type_id': values.get('kit_type_id') and int(values.get('kit_type_id')),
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