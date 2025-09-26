# -*- coding: utf-8 -*-
# from odoo import http


# class CustomerContractsManagement(http.Controller):
#     @http.route('/customer_contracts_management/customer_contracts_management', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/customer_contracts_management/customer_contracts_management/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('customer_contracts_management.listing', {
#             'root': '/customer_contracts_management/customer_contracts_management',
#             'objects': http.request.env['customer_contracts_management.customer_contracts_management'].search([]),
#         })

#     @http.route('/customer_contracts_management/customer_contracts_management/objects/<model("customer_contracts_management.customer_contracts_management"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('customer_contracts_management.object', {
#             'object': obj
#         })

