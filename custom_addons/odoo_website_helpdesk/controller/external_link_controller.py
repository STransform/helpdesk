from odoo import http, _
from odoo.http import request
import werkzeug.utils

class ExternalLinkController(http.Controller):

    @http.route('/external_system/redirect', type='http', auth='user', website=True)
    def redirect_external_system(self, **kwargs):
        """
        Redirect logged-in user to the configured external system URL.
        """
        url = request.env['ir.config_parameter'].sudo().get_param('odoo_website_helpdesk.external_project_url')
        
        if not url:
            # Fallback if no URL is set
            return request.render('http_routing.404')
            
        return werkzeug.utils.redirect(url)
