from odoo import fields, models

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    show_available_stock_on_requisition = fields.Boolean(
        string="Show Available Stock on Requisition Lines",
        config_parameter='store.show_available_stock_on_requisition',
        help="If checked, the 'In Stock Quantity' will be visible on store requisition lines for all users. Only Store Keepers can change this setting."
    )