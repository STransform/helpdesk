# -*- coding: utf-8 -*-
# from odoo import http


# class CustomAddons/procurement-standalone(http.Controller):
#     @http.route('/custom_addons/procurement-standalone/custom_addons/procurement-standalone', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/custom_addons/procurement-standalone/custom_addons/procurement-standalone/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('custom_addons/procurement-standalone.listing', {
#             'root': '/custom_addons/procurement-standalone/custom_addons/procurement-standalone',
#             'objects': http.request.env['custom_addons/procurement-standalone.custom_addons/procurement-standalone'].search([]),
#         })

#     @http.route('/custom_addons/procurement-standalone/custom_addons/procurement-standalone/objects/<model("custom_addons/procurement-standalone.custom_addons/procurement-standalone"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('custom_addons/procurement-standalone.object', {
#             'object': obj
#         })

