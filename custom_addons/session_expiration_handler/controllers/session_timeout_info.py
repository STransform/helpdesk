from odoo import http
from odoo.http import route, request
import logging

_logger = logging.getLogger(__name__)

class SessionTimeoutInfoController(http.Controller):

    @route('/web/session/session_timeout_info', type='json', auth="user", csrf=False)
    def session_info(self):

        env_section = 'ir.config_parameter'

        try:
            session_timeout = request.env[env_section].sudo().get_param('session_expiration_handler.seh_expiration_timeout', 30)
            redirect_page = request.env[env_section].sudo().get_param('session_expiration_handler.seh_redirect_page', 30)
            _logger.info("session_timeout parameter value: %s", session_timeout)
        except Exception as e:
            _logger.error("Cannot get the value for session_timeout parameter: %s", e)
            session_timeout = 30
            redirect_page = "message"

        user_lang = request.env.user.lang or 'en_US'
        default_lang = request.env[env_section].sudo().get_param('web.lang', 'en_US')

        return {
            'redirect_page': redirect_page,
            'session_timeout': session_timeout,
            'time_measure': "minutes",
            'user_lang': user_lang,
            'default_lang': default_lang,
        }
