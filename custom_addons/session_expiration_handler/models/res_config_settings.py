from odoo import fields, models


class SessionExpirationHandlerResConfigSettings(models.TransientModel):
    _inherit = ['res.config.settings']

    seh_expiration_timeout = fields.Integer(string="Session Timeout (min)",
                                            default=30,
                                            config_parameter='session_expiration_handler.seh_expiration_timeout')

    seh_redirect_page = fields.Selection([
        ('message', 'Expiration Message'),
        ('login', 'Login Page'),
    ], string="Redirect Page", default="message", config_parameter='session_expiration_handler.seh_redirect_page')

