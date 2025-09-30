from odoo import models, fields, api, _
from odoo.exceptions import UserError

class ContractDeliverable(models.Model):
    _name = 'contract.deliverable'
    _description = 'Contract Deliverable'
    _inherit = ['mail.thread']

    contract_id = fields.Many2one('customer.contract', string='Contract',ondelete='cascade')
    subcontract_id = fields.Many2one('sub.contract', string='Subcontract',ondelete='cascade')
    description = fields.Text('Deliverable Description', required=True)
    planned_completion_date = fields.Date('Planned Completion Date', required=True)
    technical_documents = fields.Binary('Technical Documents')
    delivery_date = fields.Date('Delivery Date')
    acceptance_status = fields.Selection([
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], string='Acceptance Status', default='pending')
    client_feedback = fields.Text('Client Feedback')
    proof_acceptance = fields.Binary('Proof of Acceptance')
    project_task_id = fields.Many2one('project.task', string='Related Task')
    
    
    # validate planned_completion_date is between contract start_date and end_date
    @api.constrains('planned_completion_date')
    def _check_planned_completion_date(self):
        for record in self:
            if record.contract_id:
                if not (record.contract_id.start_date <= record.planned_completion_date <= record.contract_id.end_date):
                    raise UserError(_("Planned Completion Date must be between the Contract's Start Date and End Date."))
    
