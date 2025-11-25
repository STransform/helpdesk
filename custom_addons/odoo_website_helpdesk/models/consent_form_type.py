from odoo import fields, models

class ConsentFormType(models.Model):
    _name = 'consent.form.type'
    _description = 'Consent Form Type'

    name = fields.Char(string='Name', required=True)
