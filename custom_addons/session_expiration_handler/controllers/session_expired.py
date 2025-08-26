from odoo import http
from odoo.http import request

class SessionExpiredController(http.Controller):

    @http.route('/session/expired', type='http', auth='public', website=True)
    def session_expired(self, **kwargs):
        lang = request.context.get('lang', 'es_ES')
        env = request.env(context=dict(request.env.context, lang=lang))

        with env.cr.savepoint():
            return http.request.render('session_expiration_handler.session_expired_template')
