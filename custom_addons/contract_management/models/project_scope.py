from odoo import models, fields, api
from odoo.exceptions import ValidationError

class ProjectScope(models.Model):
    _name = 'project.scope'
    _description = 'Project Scope'

    name = fields.Char(string='Scope Name', required=True)
    contract_id = fields.Many2one('contract.management', string='Contract', required=True)
    deliverable_ids = fields.One2many('scope.deliverables', 'scope_id', string='Deliverables')
    completion_date = fields.Date(string='Completion Date', required=True)
    status = fields.Selection([('not_started', 'Not Started'), ('in_progress', 'In Progress'), ('completed', 'Completed')], string='Status', default='not_started', required=True)
    notes = fields.Html(string='Notes')
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments')

    