from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class HRAnnualPlan(models.Model):
    _name = 'planning.hr.annual.plan'
    _description = 'HR Annual Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'year desc'

    name = fields.Char(
        string="Annual HR Plan",
        compute="_compute_name",
        store=True,
        tracking=True
    )

    strategic_plan_id = fields.Many2one(
        'planning.strategic.plan',
        string='Annual Company Plan',
        required=True,
        tracking=True
    )

    year = fields.Selection(
        string='Year',
        related='strategic_plan_id.year',
        store=True,
        tracking=True
    )

    date = fields.Date(
        string="Date",
        required=True,
        default=fields.Date.today,
        tracking=True
    )

    # Computed relation: approved HR quarter plans
    quarter_plan_ids = fields.One2many(
        'planning.hr.quarter.plan',
        'annual_plan_id',
        compute="_compute_quarter_plan_ids",
        string="HR Quarter Plans",
        store=True,
        tracking=True
    )

    description = fields.Html(string="Description")

    _sql_constraints = [
        ('unique_year', 'unique(year)', 'The HR annual plan must be unique per year!')
    ]

    @api.depends('year')
    def _compute_name(self):
        for rec in self:
            rec.name = f"HR Annual Plan {rec.year}"

    @api.depends('year')
    def _compute_quarter_plan_ids(self):
        for rec in self:
            if rec.year:
                rec.quarter_plan_ids = self.env['planning.hr.quarter.plan'].search([
                    ('year', '=', rec.year),
                    ('state', '=', 'approved')
                ])
            else:
                rec.quarter_plan_ids = False


    
