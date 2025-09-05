from odoo import models, fields, api,_
from odoo.exceptions import ValidationError

class HRQuarterPlan(models.Model):
    _name = 'planning.hr.quarter.plan'
    _description = 'HR Quarter Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    def _get_list_of_year(self):
        current_year = fields.Date.today().year
        return [(str(y), str(y)) for y in range(current_year - 2, current_year + 5)]
    
    strategic_plan_id = fields.Many2one('planning.strategic.plan', string='Strategic Plan', required=True, tracking=True)
    name = fields.Char(string='Name', compute='_compute_name', tracking=True)
    year = fields.Selection(string='Year', tracking=True, related='strategic_plan_id.year',store=True)
    quarter = fields.Selection(
        selection=[
            ('Q1', 'First Quarter'), 
            ('Q2', 'Second Quarter'),
            ('Q3', 'Third Quarter'),
            ('Q4', 'Fourth Quarter')], 
        string='Quarter', required=True, tracking=True)
    date = fields.Date(string='Date', required=True, default=fields.Date.today, tracking=True)
    start_date = fields.Date(string='Start Date', required=True, tracking=True)
    end_date = fields.Date(string='End Date', required=True, tracking=True)
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('open', 'Open'),
            ('close', 'Close')],
        string='Status', required=True, default='draft', tracking=True)

    hr_quarter_plan_objective_ids = fields.One2many('planning.hr.quarter.plan.objective', 'hr_quarter_plan_id', string='HR Quarter Plan Objectives', tracking=True)
    hr_quarter_recruitment_plan_ids = fields.One2many('planning.hr.quarter.recuritment.plan', 'hr_quarter_plan_id', string='HR Quarter Recruitment Plans', tracking=True)
    hr_quarter_training_plan_ids = fields.One2many('planning.hr.quarter.training.plan', 'hr_quarter_plan_id', string='HR Quarter Training Plans', tracking=True)

    attachment_ids = fields.Many2many('ir.attachment', string='Attachments', tracking=True)
    description = fields.Html(string="Description")

    _sql_constraints  = [
        ('unique_quarter_plan', 'unique(year, quarter)', 'The quarter plan must be unique per year and quarter!'),
    ]

    @api.onchange('start_date','end_date')
    def _onchange_start_end_date(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError(_('The start date must be before the end date.'))
        
    @api.depends('start_date','end_date')
    def _validate_start_end_date(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError(_('The start date must be before the end date.'))
        
    # check date overlap
    @api.constrains('start_date', 'end_date')
    def _check_date_overlap(self):
        for record in self:
            overlapping_records = self.search([
                ('id', '!=', record.id),
                ('start_date', '<=', record.end_date),
                ('end_date', '>=', record.start_date)
            ])
            if overlapping_records:
                raise ValidationError(_('There is an overlapping quarter plan.'))

    @api.depends('year', 'quarter')
    def _compute_name(self):
        for record in self:
            record.name = f"HR Plan {record.year} - {record.quarter}"


class HRQuarterPlanObjective(models.Model):
    _name = 'planning.hr.quarter.plan.objective'
    _description = 'HR Quarter Plan Objective'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    hr_quarter_plan_id = fields.Many2one('planning.hr.quarter.plan', string='HR Quarter Plan', tracking=True)
    hr_quarter_plan_objective_detail_ids = fields.One2many('planning.hr.quarter.plan.objective.detail', 'hr_quarter_plan_objective_id', string='HR Quarter Plan Objective Details', tracking=True)
    
    objective_id = fields.Many2one(
        'planning.annual.objectives',
        string="Objective",
        required=True, tracking=True
    )
    
    kpi_id = fields.Many2one(
        'planning.key.performance.indicators',
        string="Key Performance Indicator",
        required=True, tracking=True
    )
    available_kpi_ids = fields.Many2many(
        'planning.key.performance.indicators',
        compute="_compute_available_kpi_ids",
        store=False,   # don't store, compute on the fly
        string="Available KPIs", tracking=True
    )
    
    available_objective_ids = fields.Many2many(
        'planning.annual.objectives',
        compute="_compute_available_objective_ids",
        store=False,   # don't store, compute on the fly
        string="Available Objectives", tracking=True
    )

    quarter_target = fields.Float(string='Quarter Target', required=True, tracking=True)
    
    @api.depends('objective_id','hr_quarter_plan_id')
    def _compute_available_objective_ids(self):
        for rec in self:
            if rec.hr_quarter_plan_id:
                all_objectives = self.env['planning.annual.objectives'].search([])
                used_objectives = rec.hr_quarter_plan_id.hr_quarter_plan_objective_ids.mapped('objective_id')
                rec.available_objective_ids = all_objectives - used_objectives
            else:
                rec.available_objective_ids = False

    @api.depends('objective_id','hr_quarter_plan_id')
    def _compute_available_kpi_ids(self):
        for rec in self:
            if rec.objective_id:
                all_kpi = self.env['planning.key.performance.indicators'].search([('annual_objective_id', '=', rec.objective_id.id)])
                used_kpi = self.hr_quarter_plan_id.hr_quarter_plan_objective_ids.mapped('kpi_id')
                                
                rec.available_kpi_ids = all_kpi - used_kpi
            else:
                rec.available_kpi_ids = False
    
    @api.onchange('quarter_target')
    def _onchange_quarter_target(self):
        if self.quarter_target and self.quarter_target < 0:
            raise ValidationError(_('The quarter target must be non negative'))

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

class HRQuarterPlanObjectiveDetail(models.Model):
    _name = 'planning.hr.quarter.plan.objective.detail'
    _description = 'HR Quarter Plan Objective Detail'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'major_activity'

    hr_detail_quarter_plan_ids = fields.One2many('hr.quarter.plan.objective.detail.activity', 'hr_quarter_plan_objective_detail_id', string='Detail Activities', tracking=True)
    hr_quarter_plan_objective_id = fields.Many2one('planning.hr.quarter.plan.objective', string='HR Quarter Plan Objective', tracking=True)
    major_activity = fields.Char(string='Major Activity', required=True, tracking=True)
    total_weight = fields.Float(string='Total Weight', compute='_compute_total_weight', store=True, tracking=True)

    @api.depends('hr_detail_quarter_plan_ids.weight')
    def _compute_total_weight(self):
        for record in self:
            record.total_weight = sum(record.hr_detail_quarter_plan_ids.mapped('weight'))
            sub_total = sum(record.hr_quarter_plan_objective_id.hr_quarter_plan_objective_detail_ids.mapped('total_weight'))
            if sub_total > record.hr_quarter_plan_objective_id.quarter_target:
                raise ValidationError(_('The total sub weight exceeds the quarter target.'))

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
        
class HRQuarterPlanObjectiveDetailActivity(models.Model):
    _name = 'hr.quarter.plan.objective.detail.activity'
    _description = 'HR Quarter Plan Objective Detail Activity'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    hr_quarter_plan_objective_detail_id = fields.Many2one('planning.hr.quarter.plan.objective.detail', string='HR Quarter Plan Objective Detail', tracking=True)
    detail_activity = fields.Html(string='Detail Activity', required=True, tracking=True)
    weight = fields.Float(string='Weight', required=True, tracking=True)
    
    @api.onchange('weight')
    def _onchange_weight(self):
        if self.weight and self.weight < 0:
            raise ValidationError(_("The weight must be non negetive"))

class HRQuarterRecruitmentPlan(models.Model):
    _name = 'planning.hr.quarter.recuritment.plan'
    _description = 'HR Quarter Recuritment Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    hr_quarter_plan_id = fields.Many2one('planning.hr.quarter.plan', string='HR Quarter Plan', tracking=True)
    job_position_id = fields.Many2one('hr.job', string='Job Position', required=True, tracking=True)
    number_of_recruitment = fields.Integer(string='Number of Recruitment', required=True, tracking=True)
    gender = fields.Selection(selection=[
        ('any', 'Any'),
        ('male', 'Male'),
        ('female', 'Female')],
        string='Gender', default='any', required=True, tracking=True)
    employment_type = fields.Many2many('hr.contract.type', string="Employment Type", required=True)
    department_id = fields.Many2one('hr.department', string='Department', required=True, tracking=True)
    
    @api.onchange('number_of_recruitment')
    def _onchange_number_of_recruitment(self):
        if self.number_of_recruitment and self.number_of_recruitment <= 0:
            raise ValidationError(_("The number of recruitment must be greter than 0 "))
    
    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
    

class HRQuarterTrainingPlan(models.Model):
    _name = 'planning.hr.quarter.training.plan'
    _description = 'HR Quarter Training Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'topic'
    _order = 'create_date desc'

    hr_quarter_plan_id = fields.Many2one('planning.hr.quarter.plan', string='HR Quarter Plan', tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', required=True, tracking=True)
    female_trainee = fields.Integer(string='Female Trainee', required=True, tracking=True)
    male_trainee = fields.Integer(string='Male Trainee', required=True, tracking=True)
    total_trainee = fields.Integer(string='Total Trainee', compute='_compute_total_trainee', store=True, tracking=True)
    term = fields.Many2one('term.of.training', string="Training Term")
    topic = fields.Char(string='Topic', required=True, tracking=True)
    
    
    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
    
    @api.onchange('female_trainee','male_trainee')
    def _onchange_trainee(self):
        if self.female_trainee and self.female_trainee < 0:
            raise ValidationError(_("The Number of female Trainee must be non negetive"))
        if self.male_trainee and self.male_trainee < 0:
            raise ValidationError(_("The Number of male Trainee must be non negetive"))
    
    @api.depends('female_trainee', 'male_trainee')
    def _compute_total_trainee(self):
        for record in self:
            record.total_trainee = record.female_trainee + record.male_trainee