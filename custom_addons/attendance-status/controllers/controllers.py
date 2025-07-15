# -*- coding: utf-8 -*-
# from odoo import http


# class CustomAddons/attendance-status(http.Controller):
#     @http.route('/custom_addons/attendance-status/custom_addons/attendance-status', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/custom_addons/attendance-status/custom_addons/attendance-status/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('custom_addons/attendance-status.listing', {
#             'root': '/custom_addons/attendance-status/custom_addons/attendance-status',
#             'objects': http.request.env['custom_addons/attendance-status.custom_addons/attendance-status'].search([]),
#         })

#     @http.route('/custom_addons/attendance-status/custom_addons/attendance-status/objects/<model("custom_addons/attendance-status.custom_addons/attendance-status"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('custom_addons/attendance-status.object', {
#             'object': obj
#         })

