# -*- coding: utf-8 -*-

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    module_purchase_panel = fields.Boolean("Purchase Panels")

    # set the default value of the module_purchase_panel field to True
    def get_values(self):
        res = super(ResConfigSettings, self).get_values()
        res.update(
            module_purchase_panel=self.env['ir.config_parameter'].sudo().get_param('module_purchase_panel')
        )
        return res

    # save the value of the module_purchase_panel field to the ir.config_parameter model

    def set_values(self):
        super(ResConfigSettings, self).set_values()
        self.env['ir.config_parameter'].sudo().set_param('module_purchase_panel', self.module_purchase_panel)
