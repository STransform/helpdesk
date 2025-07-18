# -*- coding: utf-8 -*-
# from odoo import http


# class CustomAddons/custom-leave-working-hours(http.Controller):
#     @http.route('/custom_addons/custom-leave-working-hours/custom_addons/custom-leave-working-hours', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/custom_addons/custom-leave-working-hours/custom_addons/custom-leave-working-hours/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('custom_addons/custom-leave-working-hours.listing', {
#             'root': '/custom_addons/custom-leave-working-hours/custom_addons/custom-leave-working-hours',
#             'objects': http.request.env['custom_addons/custom-leave-working-hours.custom_addons/custom-leave-working-hours'].search([]),
#         })

#     @http.route('/custom_addons/custom-leave-working-hours/custom_addons/custom-leave-working-hours/objects/<model("custom_addons/custom-leave-working-hours.custom_addons/custom-leave-working-hours"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('custom_addons/custom-leave-working-hours.object', {
#             'object': obj
#         })

