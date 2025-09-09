from odoo import models, fields, api
from odoo.exceptions import ValidationError

class ProjectMilestone(models.Model):
    _name = 'project.milestone'
    _description = 'Project Milestone'

    name = fields.Char(string='Milestone Name', required=True)
    scope_id = fields.Many2one('project.scope', string='Project Scope', required=True)
    description = fields.Text(string='Description', required=True)
    planned_amount = fields.Float(string='Planned Amount', required=True)
    paid_amount = fields.Float(string='Paid Amount', required=True, default=0.0)
    remaining_amount = fields.Float(string='Remaining Amount', compute='_compute_remaining_amount', store=True)
    due_date = fields.Date(string='Due Date', required=True)
    invoice_id = fields.One2many('account.move', 'milestone_id', string='Invoice')
    status = fields.Selection([('not_due', 'Not Due'), ('due', 'Due'), ('paid', 'Paid')], string='Status', compute='_compute_status', store=True, readonly=True)

    @api.depends('due_date', 'paid_amount', 'planned_amount')
    def _compute_status(self):
        for record in self:
            if record.paid_amount >= record.planned_amount:
                record.status = 'paid'
            elif record.due_date and fields.Date.today() > record.due_date:
                record.status = 'due'
            else:
                record.status = 'not_due'

    @api.depends('planned_amount', 'paid_amount')
    def _compute_remaining_amount(self):
        for record in self:
            record.remaining_amount = record.planned_amount - record.paid_amount
            

class AccountMove(models.Model):
    _inherit = 'account.move'

    milestone_id = fields.Many2one('project.milestone', string='Milestone')