from odoo import models, fields, api,_
from odoo.exceptions import ValidationError

class Theme(models.Model):
    _name = 'planning.theme'
    _description = 'Planning Theme'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Theme Name', required=True, tracking=True)
    description = fields.Text(string='Description', tracking=True)
    annual_objective_id = fields.One2many('planning.annual.objectives', 'theme_id', string='Annual Objectives', tracking=True)

    _sql_constraints = [
        ('unique_name', 'unique (name)', 'Theme name must be unique!'),
    ]
    
    def action_open_form(self):
        """ Open form view from list button """
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

class AnnualObjectives(models.Model):
    _name = 'planning.annual.objectives'
    _description = 'Annual Objectives'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Objective Name', required=True, tracking=True)
    description = fields.Text(string='Description', tracking=True)
    theme_id = fields.Many2one('planning.theme', string='Theme', tracking=True)
    key_performance_indicator_id = fields.One2many('planning.key.performance.indicators', 'annual_objective_id', string='Key Performance Indicators', tracking=True)

    ## add unique constraint for name and theme_id
    _sql_constraints = [
        ('unique_name_theme', 'unique (name, theme_id)', 'Objective name must be unique for the same theme!'),
    ]
    
    def action_open_form(self):
        """ Open form view from list button """
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
        
class KeyPerformanceIndicators(models.Model):
    _name = 'planning.key.performance.indicators'
    _description = 'Key Performance Indicators'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Indicator Name', required=True, tracking=True)
    description = fields.Text(string='Description', tracking=True)
    annual_objective_id = fields.Many2one('planning.annual.objectives', string='Annual Objective', tracking=True)

    ## add unique constraint for name and annual_objective_id
    _sql_constraints = [
        ('unique_name_annual_objective', 'unique (name, annual_objective_id)', 'Indicator name must be unique for the same annual objective!'),
    ]
    
    def action_open_form(self):
        """ Open form view from list button """
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
        

class StrategicPlan(models.Model):
    _name = 'planning.strategic.plan'
    _description = "Annual Plan"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    
    def _get_list_of_year(self):
        current_year = fields.Date.today().year
        return [(str(y), str(y)) for y in range(current_year - 2, current_year + 5)]

    name = fields.Char(string="Plan Name", compute="_compute_name",store=True, tracking=True)
    year = fields.Selection(selection=_get_list_of_year, string="Year", required=True, tracking=True)
    date = fields.Date(string="Date", required=True, default=fields.Date.today(), tracking=True)
    strategic_plan_line_ids = fields.One2many('planning.strategic.plan.line', 'strategic_plan_id', string="Annual Plan Lines", tracking=True)
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments', tracking=True)
    description = fields.Html(string="Description")
    total_target = fields.Float(string="Total Target", compute="_compute_total_target", store=True, tracking=True)
    state = fields.Selection(selection=[
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ], string="Status", default='draft', tracking=True)
    rejection_reason = fields.Text(string="Rejection Reason", tracking=True, readonly=True)
    
    strategic_recruitment_plan_ids = fields.One2many('planning.hr.strategic.recruitment.plan', 'strategic_plan_id', string="Strategic Recruitment Plan", tracking=True)
    strategic_training_plan_ids = fields.One2many('planning.hr.strategic.training.plan', 'strategic_plan_id', string="Strategic Training Plan", tracking=True)
    strategic_procurement_item_plan_ids = fields.One2many('planning.procurement.annual.item.plan', 'strategic_plan_id', string="Strategic Procurement Item Plan", tracking=True)
    _sql_constraints = [
        ('unique_year', 'unique(year)', 'Annual Plan Year must be unique!'),
    ]
    
    @api.depends('strategic_plan_line_ids.weight')
    def _compute_total_target(self):
        for plan in self:
            total = sum(line.weight for line in plan.strategic_plan_line_ids)
            print(total)
            if total > 100:
                raise ValidationError("Total weight cannot be greater than 100%")
            if total < 0:
                raise ValidationError("Total weight cannot be less than 0%")
            plan.total_target = total

    @api.depends('year')
    def _compute_name(self):
        for plan in self:
            if plan.year:
                plan.name = f"{self.env.company.name} Annual Plan for {plan.year}"

    
    # ----------------------
    # Approval Workflow
    # ----------------------
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    def action_submit(self):
        self.ensure_one()
        if self.state != 'draft':
            raise ValidationError(_("Only Draft Plans can be submitted."))
        if not self.env.user.has_group('user_group.group_planning_directorate'):
            raise ValidationError(_("Only Planning Directorate can submit the Plan."))

        self.state = 'submitted'
        message = f"Strategic Annual Plan for {self.year} has been submitted."
        title = "Strategic Plan Submitted"
        ceo_user = self.env.ref('user_group.group_ceo').users

        for user in ceo_user:
            self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
            user.notify_success(title=title, message=message)

        self.env.user.notify_success(message="Plan submitted successfully")

    def action_approve(self):
        self.ensure_one()
        if self.state != 'submitted':
            raise ValidationError(_("Only Submitted Plans can be approved."))
        if not self.env.user.has_group('user_group.group_ceo'):
            raise ValidationError(_("Only CEO can approve the Plan."))

        self.state = 'approved'
        message = f"CEO approved the Strategic Annual Plan for {self.year}."
        title = "Strategic Plan Approved"
        planning_user = self.env.ref('user_group.group_planning_directorate').users

        for user in planning_user:
            self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
            user.notify_success(title=title, message=message)

        self.env.user.notify_success(message="Plan approved successfully")

    def action_set_to_draft(self):
        self.ensure_one()
        if self.state != 'rejected':
            raise ValidationError(_("Only Rejected Plans can be reset to Draft."))
        if not self.env.user.has_group('user_group.group_planning_directorate'):
            raise ValidationError(_("Only Planning Directorate can reset the Plan."))

        self.state = 'draft'

    def action_reject(self):
        self.ensure_one()
        if self.state not in ['submitted']:
            raise ValidationError(_("Only Submitted Plans can be rejected."))

        return {
            'name': _('Reject Strategic Plan'),
            'type': 'ir.actions.act_window',
            'res_model': 'planning.strategic.plan.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id}
        }
class StrategicPlanLine(models.Model):
    _name = 'planning.strategic.plan.line'
    _description = "Annual Plan Line"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    strategic_plan_id = fields.Many2one('planning.strategic.plan', string="Annual Plan", tracking=True)
    theme_id = fields.Many2one('planning.theme', string="Theme", tracking=True)
    weight = fields.Float(string="Weight(%)", required=True, tracking=True)
    strategic_plan_line_objective_ids = fields.One2many('planning.strategic.plan.line.objective', 'strategic_plan_line_id', string="Annual Plan Line Objectives", tracking=True)
    available_theme_ids = fields.Many2many(
        'planning.theme',
        compute="_compute_available_theme_ids",
        store=False,   # don't store, compute on the fly
        string="Available Themes", tracking=True
    )
    total_sub_weight = fields.Float(string="Total Sub Weight", compute="_compute_total_sub_weight", tracking=True)

    @api.depends('strategic_plan_id','theme_id')
    def _compute_available_theme_ids(self):
        for line in self:
            if line.strategic_plan_id:
                all_themes = self.env['planning.theme'].search([])
                used_themes = line.strategic_plan_id.strategic_plan_line_ids.mapped('theme_id')
                
                line.available_theme_ids = all_themes - used_themes
            else:
                line.available_theme_ids = False
    
    _sql_constraints = [
        ('unique_theme', 'unique(strategic_plan_id, theme_id)', 'Theme must be unique in the Annual Plan!'),
    ]

    @api.depends('strategic_plan_line_objective_ids.current_year_weight')
    def _compute_total_sub_weight(self):
        for line in self:
            if line.strategic_plan_line_objective_ids:
                total = sum(obj.current_year_weight for obj in line.strategic_plan_line_objective_ids)
                if total > line.weight:
                    raise ValidationError("Total Sub Weight cannot be greater than Line Weight")
                if total < 0:
                    raise ValidationError("Total Sub Weight cannot be negative")
                line.total_sub_weight = total
            else:
                line.total_sub_weight = 0

    @api.onchange('weight')
    def _onchange_weight(self):
        if self.weight and self.weight < 0:
            raise ValidationError("Weight cannot be negative")

    def action_open_form(self):
        """ Open form view from list button """
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

class StrategicPlanLineObjective(models.Model):
    _name = 'planning.strategic.plan.line.objective'
    _description = "Annual Plan Line Objective"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    
    strategic_plan_line_id = fields.Many2one(
        'planning.strategic.plan.line', string="Annual Plan Line", tracking=True
    )
    theme_id = fields.Many2one(
        related='strategic_plan_line_id.theme_id',
        store=True,
        string="Theme", tracking=True
    )
    
    annual_objective_id = fields.Many2one(
        'planning.annual.objectives',
        string="Annual Objective",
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

    last_year_weight = fields.Float(string="Last Year Performance(%)", required=True, tracking=True)
    current_year_weight = fields.Float(string="Current Year Plan(%)", required=True, tracking=True)
    first_quarter_target_weight = fields.Float(string="First Quarter Target(%)", required=True, tracking=True)
    second_quarter_target_weight = fields.Float(string="Second Quarter Target(%)", required=True, tracking=True)
    third_quarter_target_weight = fields.Float(string="Third Quarter Target(%)", required=True, tracking=True)
    fourth_quarter_target_weight = fields.Float(string="Fourth Quarter Target(%)", required=True, tracking=True)

    total_target_weight = fields.Float(string="Total Target Weight(%)", compute="_compute_total_target_weight", store=True)

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.onchange('last_year_weight', 'current_year_weight', 'first_quarter_target_weight', 'second_quarter_target_weight', 'third_quarter_target_weight', 'fourth_quarter_target_weight')
    def _onchange_weight(self):
        if self.last_year_weight and self.last_year_weight < 0:
            raise ValidationError("Last Year Performance cannot be negative")
        if self.current_year_weight and self.current_year_weight < 0:
            raise ValidationError("Current Year Plan cannot be negative")
        if self.first_quarter_target_weight and self.first_quarter_target_weight < 0:
            raise ValidationError("First Quarter Target cannot be negative")
        if self.second_quarter_target_weight and self.second_quarter_target_weight < 0:
            raise ValidationError("Second Quarter Target cannot be negative")
        if self.third_quarter_target_weight and self.third_quarter_target_weight < 0:
            raise ValidationError("Third Quarter Target cannot be negative")
        if self.fourth_quarter_target_weight and self.fourth_quarter_target_weight < 0:
            raise ValidationError("Fourth Quarter Target cannot be negative")

    @api.depends('first_quarter_target_weight', 'second_quarter_target_weight', 'third_quarter_target_weight', 'fourth_quarter_target_weight')
    def _compute_total_target_weight(self):
        for rec in self:
            rec.total_target_weight = rec.first_quarter_target_weight + rec.second_quarter_target_weight + rec.third_quarter_target_weight + rec.fourth_quarter_target_weight
            
            if rec.total_target_weight > 100:
                raise ValidationError("Total Target Weight cannot exceed 100%")

    @api.depends('annual_objective_id','strategic_plan_line_id')
    def _compute_available_kpi_ids(self):
        for rec in self:
            if rec.annual_objective_id:
                all_kpi = self.env['planning.key.performance.indicators'].search([('annual_objective_id', '=', rec.annual_objective_id.id)])
                used_kpi = self.strategic_plan_line_id.strategic_plan_line_objective_ids.mapped('kpi_id')
                
                rec.available_kpi_ids = all_kpi - used_kpi
            else:
                rec.available_kpi_ids = False

    @api.depends('annual_objective_id', 'strategic_plan_line_id')
    def _compute_available_objective_ids(self):
        for rec in self:
            if rec.strategic_plan_line_id:
                all_objectives = self.env['planning.annual.objectives'].search([])
                used_kpis = rec.strategic_plan_line_id.strategic_plan_line_objective_ids.mapped('kpi_id')

                available_objectives = []
                for obj in all_objectives:
                    # KPIs under this objective
                    obj_kpis = obj.key_performance_indicator_id
                    # If there is at least one KPI not yet used -> keep objective
                    if any(kpi not in used_kpis for kpi in obj_kpis):
                        available_objectives.append(obj.id)

                rec.available_objective_ids = [(6, 0, available_objectives)]
            else:
                rec.available_objective_ids = [(6, 0, [])]

class HRAnnualRecruitmentPlan(models.Model):
    _name = 'planning.hr.strategic.recruitment.plan'
    _description = 'HR Annual Recruitment Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    strategic_plan_id = fields.Many2one(
        'planning.strategic.plan',
        string='Annual Plan',
        required=True,
        tracking=True
    )
    job_position_id = fields.Many2one(
        'hr.job',
        string='Job Position',
        required=True,
        tracking=True
    )
    number_of_recruitment = fields.Integer(
        string='Number of Recruitment',
        required=True,
        tracking=True,
        default=1
    )
    gender = fields.Selection(
        selection=[
            ('any', 'Any'),
            ('male', 'Male'),
            ('female', 'Female')
        ],
        string='Gender',
        default='any',
        required=True,
        tracking=True
    )
    employment_type = fields.Many2many(
        'hr.contract.type',
        string="Employment Type",
        required=True,
        tracking=True
    )
    department_id = fields.Many2one(
        'hr.department',
        string='Department',
        required=True,
        tracking=True
    )
    
    _sql_constraints = [
        ('unique_job_position', 'unique(strategic_plan_id, job_position_id, department_id)', 'Job Position for the department must be unique in the Annual Plan!'),
    ]
    
    @api.onchange('number_of_recruitment')
    def _onchange_number_of_recruitment(self):
        if self.number_of_recruitment and self.number_of_recruitment <= 0:
            raise ValidationError(_("The number of recruitment must be greater than 0"))

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

class HRAnnualTrainingPlan(models.Model):
    _name = 'planning.hr.strategic.training.plan'
    _description = 'HR Annual Training Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    strategic_plan_id = fields.Many2one(
        'planning.strategic.plan',
        string='Annual Plan',
        required=True,
        tracking=True
    )
    department_id = fields.Many2one(
        'hr.department',
        string='Department',
        required=True,
        tracking=True
    )
    female_trainee = fields.Integer(string='Female Trainee', required=True, tracking=True)
    male_trainee = fields.Integer(string='Male Trainee', required=True, tracking=True)
    total_trainee = fields.Integer(string='Total Trainee', compute='_compute_total_trainee', store=True, tracking=True)
    term = fields.Many2one('term.of.training', string="Training Term")
    topic = fields.Char(string='Topic', required=True, tracking=True)
    description = fields.Text(string="Description")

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

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }


class ProcurementAnnualItemPlan(models.Model):
    _name = 'planning.procurement.annual.item.plan'
    _description = 'Procurement Annual Item Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    strategic_plan_id = fields.Many2one( 'planning.strategic.plan', string='Annual Plan', required=True, tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', required=True, tracking=True)
    product_id = fields.Many2one('product.product', string='Product', required=True, tracking=True)
    quantity = fields.Float(string='Quantity', required=True, tracking=True, default=1.0)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', related='product_id.uom_id')
    estimated_unit_price = fields.Float(string='Estimated Unit Price', required=True, default=0.0, tracking=True)
    total_estimated_price = fields.Float(string='Total Estimated Price', compute='_compute_total_estimated_price', store=True, tracking=True)
    procurement_method = fields.Many2one('purchase.method.custom', string='Procurement Method', required=True, tracking=True)
    description = fields.Text(string='Description')

    _sql_constraints = [
        ('unique_product_per_department', 'unique(strategic_plan_id, product_id, department_id)', 'Product for the department must be unique in the Annual Plan!'),
    ]

    @api.onchange('quantity')
    def _onchange_quantity(self):
        if self.quantity and self.quantity <= 0:
            raise ValidationError(_("The quantity must be greater than 0"))

    @api.depends('quantity', 'estimated_unit_price')
    def _compute_total_estimated_price(self):
        for rec in self:
            if rec.quantity is None or rec.estimated_unit_price is None:
                rec.total_estimated_price = 0.0
            else:
                if rec.quantity < 0 or rec.estimated_unit_price < 0:
                    raise ValidationError("Quantity and Estimated Unit Price must be non-negative.")
                rec.total_estimated_price = rec.quantity * rec.estimated_unit_price


    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }