from odoo import models, fields, api
from odoo.exceptions import ValidationError
class PerformanceEvaluationYearlySummary(models.Model):
    _name = 'performance.evaluation.yearly.summary'
    _description = 'Yearly Performance Summary'
    _order = 'year desc'

    employee_id = fields.Many2one(
        'hr.employee',
        string='Employee',
        required=True,
        tracking=True
    )
    department_id = fields.Many2one(
        'hr.department',
        string='Department',
        related='employee_id.department_id',
        store=True
    )
    job_id = fields.Many2one(
        'hr.job',
        string='Job Position',
        related='employee_id.job_id',
        store=True
    )
    year = fields.Char(
        string='Year',
        required=True,
        tracking=True
    )
    total_evaluations = fields.Integer(
        string='Total Evaluations',
        compute='_compute_summary',
        store=True
    )
    average_score = fields.Float(
        string='Average Score',
        compute='_compute_summary',
        store=True
    )
    max_score = fields.Float(
        string='Highest Score',
        compute='_compute_summary',
        store=True
    )
    min_score = fields.Float(
        string='Lowest Score',
        compute='_compute_summary',
        store=True
    )
    evaluation_ids = fields.One2many(
        'performance.evaluation',
        'employee_id',
        domain=lambda self: [('state', '=', 'employee_accepted')],
        string='Evaluations'
    )

    @api.depends('employee_id', 'year')
    def _compute_summary(self):
        for record in self:
            evaluations = self.env['performance.evaluation'].search([
                ('employee_id', '=', record.employee_id.id),
                ('state', '=', 'employee_accepted'),
                ('schedule_id.year', '=', record.year),
            ])
            scores = [eval.total_score for eval in evaluations if eval.total_score > 0]
            record.total_evaluations = len(scores)
            record.average_score = sum(scores) / len(scores) if scores else 0.0
            record.max_score = max(scores) if scores else 0.0
            record.min_score = min(scores) if scores else 0.0
            
            
    @api.model
    def generate_yearly_summaries(self):
        employees = self.env['hr.employee'].search([])
        years = list(set(self.env['performance.evaluation'].search([]).mapped('schedule_id.year')))

        for employee in employees:
            for year in years:
                existing = self.search([
                    ('employee_id', '=', employee.id),
                    ('year', '=', year)
                ])
                if not existing:
                    self.create({
                        'employee_id': employee.id,
                        'year': year
                    })
