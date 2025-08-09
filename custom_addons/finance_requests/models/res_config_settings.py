from odoo import models, fields, api

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    petty_cash_establishment_limit = fields.Float(
        string="Petty Cash Establishment Limit",
        config_parameter='account.petty_cash_establishment_limit'
    )
    petty_cash_replenishment_limit = fields.Float(
        string="Petty Cash Replenishment Limit",
        config_parameter='account.petty_cash_replenishment_limit'
    )
    petty_cash_payment_limit = fields.Float(
        string="Petty Cash Payment Limit",
        config_parameter='account.petty_cash_payment_limit'
    )

    @api.onchange('petty_cash_establishment_limit')
    def _validate_petty_cash_establishment_limit(self):
        if self.petty_cash_establishment_limit < 0:
            return {
                'warning': {
                    'title': "Invalid Amount",
                    'message': "petty cash establishment limit must be greter than zero."
                }
            }
    
    @api.onchange('petty_cash_replenishment_limit')
    def _validate_petty_cash_replenishment_limit(self):
        if self.petty_cash_replenishment_limit < 0:
            return {
                'warning': {
                    'title': "Invalid Amount",
                    'message': "petty cash replenishment limit must be greter than zero."
                }
            }
    
    @api.onchange('petty_cash_payment_limit')
    def _validate_petty_cash_payment_limit(self):
        if self.petty_cash_payment_limit < 0:
            return {
                'warning': {
                    'title': "Invalid Amount",
                    'message': "petty cash payment limit must be greter than zero."
                }
            }