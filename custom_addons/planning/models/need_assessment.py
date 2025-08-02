from odoo import models, fields, api
from odoo.exceptions import UserError, AccessError, ValidationError

class NeedAssessment(models.Model):
    _name = 'need.assessment'
    _description = 'Need Assessment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc'
    _track_duration_field = 'state'
    
    def _get_department(self):
        if not self.env.user.has_group('user_group.group_department_manager'):
            raise AccessError("You do not have permission to access to create need assessment.")
        if not self.env.user.employee_id:
            raise UserError("You must be an employee to create a need assessment.")
        if not self.env.user.employee_id.department_id:
            raise UserError("Your employee record must have a department to create a need assessment.")
        if self.env.user.employee_id.department_id.manager_id.user_id != self.env.user:
            raise UserError("You must be the manager of your department to create a need assessment.")
        return self.env.user.employee_id.department_id.id
    
    
    def _get_list_of_year(self):
        current_year = fields.Date.today().year
        return [(str(y), str(y)) for y in range(current_year - 2, current_year + 5)]
    
    name = fields.Char(string="Reference", required=True, copy=False, readonly=True, default='New')
    department_id = fields.Many2one('hr.department', string="Department", required=True, tracking=True, default= lambda self: self._get_department(), readonly=True)
    date = fields.Date(string="Request Date", default=fields.Date.today)
    year = fields.Selection(_get_list_of_year, string="Year", required=True, default=lambda self: str(fields.Date.today().year))
    note = fields.Text(string="Remarks")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed')
    ], default='draft', tracking=True)
    
    hr_need_ids = fields.One2many('hr.need.assessment', 'assessment_id', string="HR Needs")
    procurement_need_ids = fields.One2many('procurement.need.assessment', 'assessment_id', string="Procurement Needs")
    training_need_ids = fields.One2many('training.need.assessment', 'assessment_id', string="Training Needs")
    manager_id = fields.Many2one('hr.employee', string="Manager", related='department_id.manager_id', store=True, readonly=True)
    _sql_constraints = [('unique_year_department', "UNIQUE(year, department_id)", "A need assessment for this year and department already exists.")]

    

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = f"{vals.get('year', fields.Date.today().year)} Need Assessment for {self.env.user.employee_id.department_id.name}"
        return super(NeedAssessment, self).create(vals_list)

    def action_confirm(self):
        if self.state != 'draft':
            raise UserError("Need Assessment can only be confirmed in draft state.")
        if not self.env.user.has_group('user_group.group_department_manager'):
            raise AccessError("You do not have permission to confirm this need assessment.")
        if self.env.user.id != self.department_id.manager_id.user_id.id:
            raise UserError("You must be the manager of this department to confirm this need assessment.")
        
        self.state = 'confirm'
        self.env.user.notify_success("Need Assessment confirmed successfully.")
        
    def action_reset_to_draft(self):
        if self.state != 'confirm':
            raise UserError("Need Assessment can only be reset to draft state from confirm state.")
        if not self.env.user.has_group('user_group.group_department_manager'):
            raise AccessError("You do not have permission to reset this need assessment to draft state.")
        if self.env.user.id != self.department_id.manager_id.user_id.id:
            raise UserError("You must be the manager of this department to reset this need assessment to draft state.")

        self.state = 'draft'
        self.env.user.notify_success("Need Assessment reset to draft state successfully.")

class HRNeed(models.Model):
    _name = 'hr.need.assessment'
    _description = 'HR Need Assessment Line'

    assessment_id = fields.Many2one('need.assessment', string="Need Assessment", required=True, ondelete='cascade')
    job_position_id = fields.Many2one('hr.job', string="Job Position", required=True)
    quantity = fields.Integer(string="Number of Positions", default=1)
    employment_type = fields.Many2many('hr.contract.type', string="Employment Type", required=True)
    gender_preference = fields.Selection([
        ('any', 'Any'),
        ('male', 'Male'),
        ('female', 'Female')
    ], string="Gender Preference", default='any')
    estimated_time = fields.Selection([
        ('1', 'Quarter 1'),
        ('2', 'Quarter 2'),
        ('3', 'Quarter 3'),
        ('4', 'Quarter 4')
    ], string="Estimated Time", required=True, default='1')
    experience_required = fields.Html(string="Experience Required")
    qualification = fields.Html(string="Minimum Qualification")
    description = fields.Html(string="Note")

    _sql_constraints = [('unique_job_position', "UNIQUE(job_position_id, assessment_id)", "A need for this job position already exists in this need assessment for this Year.")]


class ProcurementNeed(models.Model):
    _name = 'procurement.need.assessment'
    _description = 'Procurement Need Assessment Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    assessment_id = fields.Many2one('need.assessment', string="Need Assessment", required=True, ondelete='cascade')
    department_id = fields.Many2one('hr.department', string="Department", required=True, default=lambda self: self.env.user.employee_id.department_id.id)
    product_id = fields.Many2one('product.product', string="Product", required=True)
    quantity = fields.Integer(string="Quantity", required=True, default=1)
    unit_of_measure = fields.Many2one(related='product_id.uom_id', string="Unit of Measure", readonly=True)
    estimated_unit_price = fields.Float(string="Estimated Unit Price", required=True, default=1.0)
    total_estimated_price = fields.Float(string="Total Estimated Price", compute='_compute_total_estimated_price', store=True)
    procrument_method = fields.Selection([
        ('direct_purchase', 'Direct Purchase'),
        ('tender', 'Tender'),
        ('quotation', 'Quotation')
    ], string="Procurement Method", default='direct_purchase')
    estimated_time = fields.Selection([
        ('1', 'Quarter 1'),
        ('2', 'Quarter 2'),
        ('3', 'Quarter 3'),
        ('4', 'Quarter 4')
    ], string="Estimated Time", required=True, default='1')
    estimated_delivery_time = fields.Selection([
        ('1', 'Quarter 1'),
        ('2', 'Quarter 2'),
        ('3', 'Quarter 3'),
        ('4', 'Quarter 4')
    ], string="Estimated Delivery Time", required=True, default='1')
    description = fields.Text(string="Note")
    
    _sql_constraints = [('unique_product_department', "UNIQUE(product_id, department_id, assessment_id)", "A procurement need for this product and department already exists in this need assessment for this Year.")]

    @api.depends('quantity', 'estimated_unit_price')
    def _compute_total_estimated_price(self):
        for record in self:
            if record.quantity <= 0 or record.estimated_unit_price <= 0:
                raise ValidationError("Quantity and Estimated Unit Price must be non-negative.")
            
            record.total_estimated_price = record.quantity * record.estimated_unit_price if record.quantity and record.estimated_unit_price else 0.0
    
    
    @api.onchange('estimated_time','estimated_delivery_time')
    def _onchage_time_validation(self):
        if self.estimated_time and self.estimated_delivery_time:
            if int(self.estimated_time) > int(self.estimated_delivery_time):
                raise ValidationError("Estimated Delivery Time must be greater than or equal to Estimated Time.")
            
class TrainingNeed(models.Model):
    _name = 'training.need.assessment'
    _description = 'Training Need Assessment'
    _rec_name = 'topic'

    assessment_id = fields.Many2one('need.assessment', string="Need Assessment", required=True, ondelete='cascade')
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
            priorities = [line.priority for line in record.assessment_id.training_need_ids if line.id != record.id]
            if record.priority in priorities:
                raise ValidationError("Each priority must be unique within the same Training Need.")
            
