from odoo import models, fields, api

class ContractRenewWizard(models.TransientModel):
    _name = 'contract.renew.wizard'
    _description = 'Contract Renewal Wizard'

    contract_id = fields.Many2one('customer.contract')
    subcontract_id = fields.Many2one('sub.contract')
    new_start_date = fields.Date('New Start Date', default=lambda self: self.env['customer.contract'].browse(self._context.get('default_contract_id')).end_date)
    new_end_date = fields.Date('New End Date', required=True)

    def action_renew(self):
        self.ensure_one()
        if self.contract_id:
            new_contract = self.env['customer.contract'].create({
                'name': self.contract_id.name + '-Renewed',
                'customer_id': self.contract_id.customer_id.id,
                'contract_type_id': self.contract_id.contract_type_id.id,
                'tag_ids': [(6, 0, self.contract_id.tag_ids.ids)],
                'start_date': self.new_start_date,
                'end_date': self.new_end_date,
                'parent_contract_id': self.contract_id.id,
                'state': 'confirmed',
            })
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'customer.contract',
                'res_id': new_contract.id,
                'view_mode': 'form',
            }
        elif self.subcontract_id:
            new_contract = self.env['sub.contract'].create({
                'name': self.subcontract_id.name + '-Renewed',
                'customer_id': self.subcontract_id.parent_contract_id.customer_id.id,
                'contract_type_id': self.subcontract_id.contract_type_id.id,
                'tag_ids': [(6, 0, self.subcontract_id.tag_ids.ids)],
                'start_date': self.new_start_date,
                'end_date': self.new_end_date,
                'parent_contract_id': self.subcontract_id.id,
                'state': 'confirmed',
            })
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'customer.contract',
                'res_id': new_contract.id,
                'view_mode': 'form',
            }