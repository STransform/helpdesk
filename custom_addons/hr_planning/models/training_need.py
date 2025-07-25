from odoo import models, fields, api
from odoo.exceptions import ValidationError

class TrainingNeed(models.Model):
    _name = 'training.need'
    _description = 'Training Need Assessment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'
    
    def _get_default_deparment(self):
        if not self.env.user.employee_id:
            raise ValidationError("The current user does not have an associated employee record.")
        if not self.env.user.employee_id.department_id:
            raise ValidationError("The current user's employee record does not have an associated department.")
        if self.env.user.employee_id.department_id.manager_id.user_id != self.env.user:
                raise ValidationError("The current user is not the manager of the department.")
        return self.env.user.employee_id.department_id

    name = fields.Char(string='Document No.', default='New', readonly=True)
    date = fields.Date(string='Date', default=fields.Date.today, tracking=True)
    year = fields.Char(string='Year', required=True, default=lambda self: fields.Date.today().strftime('%Y'), tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', required=True, default = lambda self: self._get_default_deparment(), store=True, tracking=True)
    employee_count = fields.Integer(string='Total Number of Employees', compute='_compute_employee_counts', store=True)
    male_count = fields.Integer(string='Male Employees', compute='_compute_employee_counts', store=True)
    female_count = fields.Integer(string='Female Employees', compute='_compute_employee_counts', store=True)
    training_line_ids = fields.One2many('training.need.line', 'training_id', string='Training Lines')
    additional_comment = fields.Text(string='Additional Comment')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
    ], string='Status', default='draft', tracking=True)

    
    _sql_constraints = [ ('unique_year_department', 'unique(year, department_id)', 'The combination of year and department must be unique.')]
    
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('training.need') or 'New'
        return super(TrainingNeed, self).create(vals_list)
          
            
    @api.depends('training_line_ids.trainee_count_male', 'training_line_ids.trainee_count_female')
    def _compute_employee_counts(self):
        for record in self:
            record.male_count = sum(line.trainee_count_male for line in record.training_line_ids)
            record.female_count = sum(line.trainee_count_female for line in record.training_line_ids)
            record.employee_count = record.male_count + record.female_count

    def action_submit(self):
        self.state = 'submitted'

    def action_approve(self):
        self.state = 'approved'
str
class TrainingNeedLine(models.Model):
    _name = 'training.need.line'
    _description = 'Training Need Line'
    _rec_name = 'topic'

    training_id = fields.Many2one('training.need', string='Training Need')
    priority = fields.Integer(string='Priority', required=True)
    topic = fields.Char(string='Topic', required=True)
    trainee_count_female = fields.Integer(string='Female Trainees')
    trainee_count_male = fields.Integer(string='Male Trainees')
    total_employee_count = fields.Integer(string='Total Employees', compute='_total_employee_count', store=True)
    term = fields.Many2one('term.of.training', string="Training Term")
    
    quarter_1st = fields.Boolean(string='1st Quarter')
    quarter_2nd = fields.Boolean(string='2nd Quarter')
    quarter_3rd = fields.Boolean(string='3rd Quarter')
    quarter_4th = fields.Boolean(string='4th Quarter')
    vision_description = fields.Text(string='Vision Alignment Description')

    @api.depends('trainee_count_male', 'trainee_count_female')
    def _total_employee_count(self):
        for line in self:
            if line.trainee_count_female < 0:
                raise ValidationError("Female trainee count cannot be negative.")
            if line.trainee_count_male < 0:
                raise ValidationError("Male trainee count cannot be negative.")
            line.total_employee_count = line.trainee_count_male + line.trainee_count_female

    @api.constrains('priority')
    def _check_unique_priority(self):
        for record in self:
            priorities = [line.priority for line in record.training_id.training_line_ids if line.id != record.id]
            if record.priority in priorities:
                raise ValidationError("Each priority must be unique within the same Training Need.")
            
class TermOfTraining(models.Model):
    _name = 'term.of.training'
    _description = 'Term of Training'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    
    name = fields.Char(string='Name', required=True, tracking=True)
    description = fields.Text(string='Description', tracking=True)
    training_length = fields.Integer(string='Training Length (in months)', required=True, tracking=True)
    
    @api.constrains('training_length')
    def _check_training_length(self):
        for record in self:
            if record.training_length <= 0:
                raise ValidationError("Training length must be a positive integer.")
