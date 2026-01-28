from odoo import http, _
from odoo.http import request

class ExternalLinkController(http.Controller):

    @http.route('/external_system/redirect', type='http', auth='user', website=True)
    def redirect_external_system(self, **kwargs):
        """
        Redirect logged-in user to the configured external system URL.
        Uses JavaScript to break out of iframe and redirect top window.
        """
        url = request.env['ir.config_parameter'].sudo().get_param('odoo_website_helpdesk.external_project_url')
        
        if not url:
            # Fallback if no URL is set
            return request.render('http_routing.404')
        
        # Use JavaScript to redirect the top-level window (breaks out of iframe)
        return request.make_response(
            f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>Redirecting...</title>
            </head>
            <body>
                <p>Redirecting to external system...</p>
                <script type="text/javascript">
                    window.top.location.href = "{url}";
                </script>
            </body>
            </html>
            """,
            headers=[('Content-Type', 'text/html')]
        )

