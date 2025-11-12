from odoo import http
from odoo.http import request

class SupersetController(http.Controller):

    @http.route('/superset/dashboard/p/<dashboard_id>', type='http')
    def get_public_dashboard(self, dashboard_id, **kwargs):
        config = request.env['superset.config.settings'].sudo().search([], limit=1, order="id desc")
        if not config:
            return request.not_found()
        
        
        site_url = config.superset_site_url
        iframe_url = f"{site_url}/superset/dashboard/p/{dashboard_id}"
        print("iframe url:=========================================>>>>>>>>>>>>>>>>>>>>>>>>>", iframe_url,dashboard_id)

        return request.render(
            'odoo_apache_superset.iframe_template',
            {'embed_url': iframe_url}
        )
