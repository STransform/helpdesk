from odoo   import models, fields, api
from odoo.exceptions import ValidationError

class ScopeDeliverables(models.Model):
    _name = 'scope.deliverables'
    _description = 'Scope Deliverables'

    name = fields.Char(string='Deliverable Name', required=True)
    description = fields.Text(string='Description', required=True)
    acceptance_criteria = fields.Text(string='Acceptance Criteria', required=True)
    acceptance_status = fields.Selection([('pending', 'Pending'), ('accepted', 'Accepted'), ('rejected', 'Rejected')], string='Acceptance Status', default='pending', required=True)
    proof_of_acceptance = fields.Many2many('ir.attachment', string='Proof of Acceptance')
    scope_id = fields.Many2one('project.scope', string='Project Scope', required=True)