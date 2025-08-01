from odoo import models,fields,api
from odoo.exceptions import ValidationError

class TermOfTraining(models.Model):
    _name = 'term.of.training'
    _description = 'Term of Training'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    
    name = fields.Char(string='Name', required=True, tracking=True)
    description = fields.Text(string='Description', tracking=True)
    training_length = fields.Integer(string='Training Length (in months)', required=True, tracking=True)
    
    @api.constrains('training_length')
    def _check_training_length(self):
        for record in self:
            if record.training_length <= 0:
                raise ValidationError("Training length must be a positive integer.")
