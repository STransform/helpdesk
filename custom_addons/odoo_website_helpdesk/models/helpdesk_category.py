# -*- coding: utf-8 -*-
################################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2024-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Bhagyadev KP (<https://www.cybrosys.com>)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
################################################################################
from odoo import fields, models,api


class HelpdeskCategory(models.Model):
    _name = 'helpdesk.category'
    _description = 'Helpdesk Category (hard-coded)'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(
        string='Code', required=True, size=8,
        help='Internal code used in workflow logic (TECH / ADMIN)')

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'Category code must be unique!')
    ]
    @api.model
    def ensure_core_categories_exist(self):
        """Ensure Technical (TECH) and Admin (ADMIN) categories exist."""
        categories = [
            {'name': 'Technical', 'code': 'TECH'},
            {'name': 'Admin',     'code': 'ADMIN'},
        ]

        for vals in categories:
            category = self.sudo().search([('code', '=', vals['code'])], limit=1)
            if not category:
                self.sudo().create(vals)
            else:
                category.sudo().write({'name': vals['name']})

    # ------------------------------------------------------------------
    # Helper: fast lookup by code
    # ------------------------------------------------------------------
    @api.model
    def get_by_code(self, code):
        return self.search([('code', '=', code)], limit=1)