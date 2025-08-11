from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class PerDiemPaymentRate(models.Model):
    _name = 'per.diem.payment.rate'
    _description = 'Per Diem Payment Rate'
    _rec_name = 'rate'
 
    starting_range = fields.Float(string="Starting Range (Salary)", required=True)
    ending_range = fields.Float(string="Ending Range (Salary)", required=True)
    rate = fields.Float(string='Rate Amount', required=True)

    @api.onchange('rate')
    def _onchange_rate(self):
        if self.rate < 0:
            raise ValidationError(_("Rate cannot be negative."))

    @api.onchange('starting_range')
    def _onchange_starting_range(self):
        if self.starting_range < 0:
            raise ValidationError(_("Starting range cannot be negative."))

    @api.onchange('ending_range')
    def _onchange_ending_range(self):
        if self.ending_range < 0:
            raise ValidationError(_("Ending range cannot be negative."))

    @api.constrains('starting_range', 'ending_range')
    def _validate_ranges(self):
        for record in self:
            if record.starting_range > record.ending_range:
                raise ValidationError(_("Starting Range cannot be greater than Ending Range."))