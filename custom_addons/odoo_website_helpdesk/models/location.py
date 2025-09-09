from odoo import fields, models, api

class Location(models.Model):
    """Location model to store location details."""
    _name = 'ticket.location'
    _description = 'Location'

    name = fields.Char(string='Location Name', required=True, help='Name of the location.')
    