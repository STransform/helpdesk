# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request
from odoo.addons.web.controllers.home import Home

class DebrandWebClient(Home):
    @http.route('/web', type='http', auth="user")
    def web_client(self, s_action=None, **kw):
        if request.httprequest.path == '/odoo':
            return request.redirect('/web', 302)

        # Default to Discuss when no action is requested explicitly
        if not s_action and request.httprequest.path == '/web':
            s_action = 'mail.action_discuss'

        return super().web_client(s_action, **kw)

    @http.route(['/odoo', '/odoo/<path:subpath>'], type='http', auth="public")
    def odoo_redirect(self, subpath=None, **kw):
        target = '/web'
        if subpath:
            clean_subpath = subpath.lstrip('/')
            redirect_map = {
                'discuss': '/web#action=mail.action_discuss',
                'mail': '/web#action=mail.action_discuss',
            }
            target = redirect_map.get(clean_subpath, target)

        query_string = request.httprequest.query_string.decode()
        if query_string:
            separator = '&' if '?' in target else '?'
            target = f'{target}{separator}{query_string}'

        return request.redirect(target, 302)