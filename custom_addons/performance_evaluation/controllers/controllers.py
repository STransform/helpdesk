# -*- coding: utf-8 -*-
# from odoo import http


# class PerformanceEvaluation(http.Controller):
#     @http.route('/performance_evaluation/performance_evaluation', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/performance_evaluation/performance_evaluation/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('performance_evaluation.listing', {
#             'root': '/performance_evaluation/performance_evaluation',
#             'objects': http.request.env['performance_evaluation.performance_evaluation'].search([]),
#         })

#     @http.route('/performance_evaluation/performance_evaluation/objects/<model("performance_evaluation.performance_evaluation"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('performance_evaluation.object', {
#             'object': obj
#         })

