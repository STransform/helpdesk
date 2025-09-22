from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class DepartmentAnnualPlan(models.Model):
    _name = 'planning.department.annual.plan'
    _description = 'Department Annual Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'year desc, department_id'
    
    name = fields.Char(
        string="Annual Plan",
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
    
    department_id = fields.Many2one(
        'hr.department',
        string="Department",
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
        default=fields.Date.today(),
        tracking=True
    )
    
    available_department_ids = fields.Many2many(
        'hr.department',
        string="Available Departments",
        compute="_compute_available_departments",
        store=False
    )

    # === Computed Relation ===
    quarter_plan_ids = fields.One2many(
        'planning.department.quarter.plan',
        'annual_plan_id',
        compute="_compute_quarter_plan_ids",
        string="Quarter Plans",
        store=True,
        tracking=True
    )

    description = fields.Html(string="Description")

    _sql_constraints = [
        ('unique_department_year',
         'unique(department_id, year)',
         'The annual plan must be unique per department and year!')
    ]

    @api.depends('department_id', 'year')
    def _compute_name(self):
        for rec in self:
            dept = rec.department_id.name or "Unknown Dept"
            rec.name = f"{dept} Annual Plan {rec.year}"

    @api.depends('department_id', 'year')
    def _compute_quarter_plan_ids(self):
        for rec in self:
            if rec.department_id and rec.year:
                rec.quarter_plan_ids = self.env['planning.department.quarter.plan'].search([
                    ('department_id', '=', rec.department_id.id),
                    ('year', '=', rec.year),
                    ('state', '=' , 'approved')
                ])
            else:
                rec.quarter_plan_ids = False
    
    @api.depends('strategic_plan_id')
    def _compute_available_departments(self):
        for rec in self:
            departments = self.env['hr.department'].search([
                ('manager_id.user_id', '=', self.env.uid)
            ])
            rec.available_department_ids = departments
            

class DepartmentQuarterPlan(models.Model):
    _inherit = 'planning.department.quarter.plan'

    annual_plan_id = fields.Many2one(
        'planning.department.annual.plan',
        string="Annual Plan",
        tracking=True
    )