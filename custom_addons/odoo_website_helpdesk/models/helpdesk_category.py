# -*- coding: utf-8 -*-
from odoo import fields, models, api


class HelpdeskCategory(models.Model):
    _name = 'helpdesk.category'
    _description = 'Helpdesk Category (hard-coded)'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(
        string='Code', required=True, size=8,
        help='Internal code used in workflow logic (TECH / ADMIN / FIN)'
    )

    # Add this field to control website visibility
    website_published = fields.Boolean(
        string='Visible on Website',
        default=True,
        help="If checked, this category appears in the public ticket submission form."
    )

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'Category code must be unique!')
    ]

    @api.model
    def ensure_core_categories_exist(self):
        cats = [
            {'name': 'Technical', 'code': 'TECH',     'website_published': True},
            {'name': 'Admin',     'code': 'ADMIN',    'website_published': True},
            {'name': 'Finance',   'code': 'FINANCE',  'website_published': True}, 
        ]
        for v in cats:
            rec = self.sudo().search([('code', '=', v['code'])], limit=1)
            if not rec:
                self.sudo().create(v)
            else:
                rec.sudo().write(v)

    # ------------------------------------------------------------------
    # Helper: fast lookup by code
    # ------------------------------------------------------------------
    @api.model
    def get_by_code(self, code):
        """Return category record by code (e.g. 'FIN')"""
        return self.search([('code', '=', code.upper())], limit=1)