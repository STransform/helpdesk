# -*- coding: utf-8 -*-
from odoo import models, fields


class HelpdeskFAQ(models.Model):
    _name = 'helpdesk.faq'
    _description = 'Helpdesk FAQ'
    _order = 'id DESC'               # newest first, no sequence

    name = fields.Char(
        string='Question',
        required=True,
        translate=True,
    )
    answer = fields.Html(
        string='Answer',
        required=True,
        translate=True,
    )
    public = fields.Boolean(
        string='Public',
        default=True,
        help="Visible on the public FAQ page"
    )

    def name_get(self):
        return [(rec.id, rec.name) for rec in self]