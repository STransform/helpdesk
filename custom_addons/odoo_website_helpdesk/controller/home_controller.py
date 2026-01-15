# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request


class HelpdeskHomeController(http.Controller):
    """Controller for the main helpdesk home page."""

    @http.route(['/'], type='http', auth="public", website=True, sitemap=True)
    def helpdesk_home(self, **kw):
        """
        Render the main helpdesk home page showcasing all support types.
        Accessible at the root URL (/).
        """
        values = {
            'page_name': 'home',
        }
        return request.render('odoo_website_helpdesk.home_page', values)
