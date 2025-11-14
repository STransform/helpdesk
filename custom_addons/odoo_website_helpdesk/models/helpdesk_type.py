
from odoo import fields, models


class HelpdeskType(models.Model):
    """Helpdesk type """
    _name = 'helpdesk.type'
    _description = 'Helpdesk Type'

    name = fields.Char(string='Type', help='Types of help desk.')
