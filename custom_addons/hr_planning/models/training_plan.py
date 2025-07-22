from odoo import models, fields, api
from datetime import timedelta
from odoo.exceptions import ValidationError

class TrainingPlan(models.Model):
    _name = 'training.plan'
    _description = 'HR Training Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(string='Document No.', default='New', readonly=True)
    line_ids = fields.One2many('training.plan.line', 'plan_id', string='Training Plan Lines', required=True, tracking=True)
    plan_description = fields.Text(string='Plan Description', tracking=True)
    start_date = fields.Date(string='Start Date', tracking=True)
    end_date = fields.Date(string='End Date', compute='_compute_end_date', store=True)
    employee_count = fields.Integer(string='Total Number of Employees', compute='_compute_employee_counts', store=True)
    male_count = fields.Integer(string='Male Employees', compute='_compute_employee_counts', store=True)
    female_count = fields.Integer(string='Female Employees', compute='_compute_employee_counts', store=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
    ], string='Status', default='draft', tracking=True)


    @api.constrains('start_date', 'end_date')
    def _check_date_range(self):
        for record in self:
            if record.start_date and record.end_date:
                if record.start_date > record.end_date:
                    raise ValidationError("Start date cannot be after end date.")

                # Check for overlapping training plans
                overlapping = self.env['training.plan'].search([
                    ('id', '!=', record.id),
                    ('start_date', '<=', record.end_date),
                    ('end_date', '>=', record.start_date),
                ], limit=1)

                if overlapping:
                    raise ValidationError("Training plans cannot have overlapping date ranges.")

    @api.depends('line_ids.trainee_count_male', 'line_ids.trainee_count_female')
    def _compute_employee_counts(self):
        for record in self:
            record.employee_count = sum(line.trainee_count_male + line.trainee_count_female for line in record.line_ids)
            record.male_count = sum(line.trainee_count_male for line in record.line_ids)
            record.female_count = sum(line.trainee_count_female for line in record.line_ids)

    @api.depends('start_date')
    def _compute_end_date(self):
        for record in self:
            if record.start_date:
                record.end_date = fields.Date.to_date(record.start_date) + timedelta(days=365) - timedelta(days=1)

    @api.model
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('training.plan') or 'New'
        return super(TrainingPlan, self).create(vals_list)

    def action_confirm(self):
        self.state = 'confirmed'



class TrainingPlanLine(models.Model):
    _name = 'training.plan.line'
    _description = 'Training Plan Line'

    plan_id = fields.Many2one('training.plan', string='Training Plan', required=True, ondelete='cascade')
    department_id = fields.Many2one('hr.department', string='Department', required=True)
    training_need_id = fields.Many2one(
        'training.need', 
        string='Related Training Need',
        domain="[('department_id', '=', department_id)]"
    )

    training_need_line_id = fields.Many2one(
        'training.need.line',
        string='Training Topic',
        domain="[('training_id', '=', training_need_id)]",
        required=True
    )
    topic = fields.Char(
        string='Topic',
        related='training_need_line_id.topic',
        store=True,
        readonly=True
    )
    
    trainee_count_male = fields.Integer(string='Male Trainees')
    trainee_count_female = fields.Integer(string='Female Trainees')
    total_employee_count = fields.Integer(string='Total Employees', compute='_compute_total_employees', store=True)
    term = fields.Selection([
        ('short', 'Short Term (Up to 3 months)'),
        ('medium', 'Medium Term (3-6 months)'),
        ('long', 'Long Term (6 months - 1 year)'),
        ('very_long', 'Very Long Term (More than 1 year)'),
    ], string='Training Term', related='training_need_line_id.term', store=True, readonly=True)
    quarter_1st = fields.Boolean(string='1st Quarter', related='training_need_line_id.quarter_1st', store=True, readonly=True)
    quarter_2nd = fields.Boolean(string='2nd Quarter', related='training_need_line_id.quarter_2nd', store=True, readonly=True)
    quarter_3rd = fields.Boolean(string='3rd Quarter', related='training_need_line_id.quarter_3rd', store=True, readonly=True)
    quarter_4th = fields.Boolean(string='4th Quarter', related='training_need_line_id.quarter_4th', store=True, readonly=True)

    
    _sql_constraints = [
        ('unique_plan_department_topic', 'unique(plan_id, department_id, training_need_line_id)', 
         'The combination of Training Plan, Department, and Topic must be unique.')
    ]
    @api.depends('trainee_count_male', 'trainee_count_female')
    def _compute_total_employees(self):
        for line in self:
            if line.trainee_count_female < 0:
                raise ValidationError("Female trainee count cannot be negative.")
            if line.trainee_count_male < 0:
                raise ValidationError("Male trainee count cannot be negative.")
            line.total_employee_count = line.trainee_count_male + line.trainee_count_female
        
