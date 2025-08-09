from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class PerDiemPaymentRate(models.Model):
    _name = 'per.diem.payment.rate'
    _description = 'Perdiem Payment Payment Rate'
    _rec_name = 'position'

    position = fields.Char(string='Name', required=True)
    starting_range = fields.Float(string="Starting Range", required=True)
    ending_range = fields.Float(string="Ending Range", required=True)
    rate = fields.Float(string='Rate', required=True)

    @api.onchange('rate')
    def _onchange_rate(self):
        if self.rate < 0:
            raise ValidationError("Rate cannot be negative.")
        
    @api.onchange('starting_range')
    def _onchange_rate(self):
        if self.starting_range < 0:
            raise ValidationError("Starting range cannot be negative.")
        
    
    @api.onchange('ending_range')
    def _onchange_rate(self):
        if self.ending_range < 0:
            raise ValidationError("Ending range cannot be negative.")
        
    @api.depends('starting_range', 'ending_range')
    def _validate_ranges(self):
        for record in self:
            if record.starting_range > record.ending_range:
                raise ValidationError("Starting Range cannot greater than Ending Range")


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    per_diem_payment_rate_id = fields.Many2one('per.diem.payment.rate', string='Per Diem Payment Rate')
    