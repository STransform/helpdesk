from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

# --------------------------
# Department Quarter Plan
# --------------------------
class DepartmentQuarterPlan(models.Model):
    _name = 'planning.department.quarter.plan'
    _description = 'Department Quarter Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    def _get_list_of_year(self):
        current_year = fields.Date.today().year
        return [(str(y), str(y)) for y in range(current_year - 2, current_year + 5)]
    
    department_id = fields.Many2one(
        'hr.department',
        string="Department",
        required=True,
        tracking=True
    )

    strategic_plan_id = fields.Many2one(
        'planning.strategic.plan',
        string='Annual Plan',
        required=True,
        tracking=True
    )

    name = fields.Char(string='Name', compute='_compute_name', tracking=True)
    year = fields.Selection(
        string='Year',
        related='strategic_plan_id.year',
        store=True,
        tracking=True
    )
    quarter = fields.Selection(
        selection=[
            ('Q1', 'First Quarter'), 
            ('Q2', 'Second Quarter'),
            ('Q3', 'Third Quarter'),
            ('Q4', 'Fourth Quarter')],
        string='Quarter',
        required=True,
        tracking=True
    )
    date = fields.Date(string='Date', required=True, default=fields.Date.today, tracking=True)
    start_date = fields.Date(string='Start Date', required=True, tracking=True)
    end_date = fields.Date(string='End Date', required=True, tracking=True)

    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('submitted', 'Submitted'),
            ('planning_approved','Planning Approved'),
            ('approved', 'Approved'),
            ('rejected','Rejected')],
        string='Status',
        required=True,
        default='draft',
        tracking=True
    )
    
    available_department_ids = fields.Many2many(
        'hr.department',
        string="Available Departments",
        compute="_compute_available_departments",
        store=False
    )

    # === Relations ===
    annual_plan_id = fields.Many2one(
        'planning.department.annual.plan',
        string="Annual Plan",
        tracking=True
    )
    
    department_plan_quarter_objective_ids = fields.One2many(
        'planning.department.quarter.plan.objective',
        'department_quarter_plan_id',
        string='Quarter Plan Objectives',
        tracking=True
    )

    attachment_ids = fields.Many2many(
        'ir.attachment',
        string='Attachments',
        tracking=True
    )
    description = fields.Html(string="Description")

    rejection_reason_planning = fields.Text(string="Planning Directorate Rejection Reason", tracking=True, readonly=True)
    rejection_reason_ceo = fields.Text(string="CEO Rejection Reason", tracking=True, readonly=True)

    is_department_manager = fields.Boolean(
        string='Is Department Manager',
        compute='_compute_is_department_manager',
        store=False
    )
    
    
    # === Constraints ===
    _sql_constraints  = [
        ('unique_department_quarter_plan',
         'unique(year, quarter, department_id)',
         'The quarter plan must be unique per department, year, and quarter!')
    ]
    
    @api.depends('strategic_plan_id')
    def _compute_available_departments(self):
        for rec in self:
            departments = self.env['hr.department'].search([
                ('manager_id.user_id', '=', self.env.uid)
            ])
            rec.available_department_ids = departments
    
    @api.depends('department_id')
    def _compute_is_department_manager(self):
        for record in self:
            record.is_department_manager = self.env.user.id == record.department_id.manager_id.user_id.id

    @api.depends('year', 'quarter', 'department_id')
    def _compute_name(self):
        for record in self:
            dept = record.department_id.name or "Unknown Dept"
            record.name = f"{dept} Plan {record.year} - {record.quarter}"

    @api.constrains('start_date', 'end_date')
    def _check_date_order(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.start_date > rec.end_date:
                raise ValidationError(_('The start date must be before the end date.'))
    
    @api.constrains('start_date', 'end_date', 'department_id')
    def _check_date_overlap(self):
        for record in self:
            overlapping_records = self.search([
                ('id', '!=', record.id),
                ('department_id', '=', record.department_id.id),
                ('start_date', '<=', record.end_date),
                ('end_date', '>=', record.start_date)
            ])
            if overlapping_records:
                raise ValidationError(_('There is an overlapping quarter plan for this department.'))

    # -------------------
    # Notifications
    # -------------------
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    # -------------------
    # Workflow Actions
    # -------------------
    def action_submit(self):
        self.ensure_one()
        if self.state != 'draft':
            raise ValidationError(_("Only Plans in Draft state can be submitted"))
        
        # Example: allow only HR to submit HR, or department responsible users
        self.state = 'submitted'
        message = f"{self.department_id.name} submitted the {self.year} {self.quarter} plan"
        title = "Quarter Plan Submitted"
        planning_users = self.env.ref('user_group.group_planning_directorate').users
        for user in planning_users:
            self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
            user.notify_success(title=title, message=message)
        self.env.user.notify_success(message="Plan submitted successfully")

    def action_planning_approve(self):
        self.ensure_one()
        if self.state != 'submitted':
            raise ValidationError(_("Only Plans in Submitted state can be approved"))
        self.state = 'planning_approved'
        message = f"Planning Directorate approved the {self.year} {self.quarter} plan for {self.department_id.name}"
        title = "Quarter Plan Approved by Planning Directorate"
        dept_users = self.department_id.manager_id.user_id
        ceo_users = self.env.ref('user_group.group_ceo').users
        for user in dept_users | ceo_users:
            self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
            user.notify_success(title=title, message=message)
        self.env.user.notify_success(message="Plan approved by Planning Directorate")

    def action_approve(self):
        self.ensure_one()
        if self.state != 'planning_approved':
            raise ValidationError(_("Only Plans in Planning Approved state can be approved"))
        
        # === Link to Annual Plan if exists ===
        annual_plan = self.env['planning.department.annual.plan'].search([
            ('department_id', '=', self.department_id.id),
            ('year', '=', self.year)
        ], limit=1)

        if annual_plan:
            self.annual_plan_id = annual_plan.id
        
        self.state = 'approved'
        message = f"CEO approved the {self.year} {self.quarter} plan for {self.department_id.name}"
        title = "Quarter Plan Approved by CEO"
        dept_users = self.department_id.manager_id.user_id
        planning_users = self.env.ref('user_group.group_planning_directorate').users
        for user in dept_users | planning_users:
            self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
            user.notify_success(title=title, message=message)
        self.env.user.notify_success(message="Plan approved by CEO")

    def action_set_to_draft(self):
        self.ensure_one()
        if self.state != 'rejected':
            raise ValidationError(_("Only Plans in Rejected state can be set to draft"))
        self.state = 'draft'

    def action_reject(self):
        self.ensure_one()
        if self.state not in ['submitted', 'planning_approved']:
            raise ValidationError(_("Only Submitted or Planning Approved Plans can be rejected"))

        return {
            'name': _('Reject Department Quarter Plan'),
            'type': 'ir.actions.act_window',
            'res_model': 'planning.department.quarter.plan.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id}
        }

    
    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }


# --------------------------
# Department Quarter Plan Objective
# --------------------------
class DepartmentQuarterPlanObjective(models.Model):
    _name = 'planning.department.quarter.plan.objective'
    _description = 'Department Quarter Plan Objective'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    department_quarter_plan_id = fields.Many2one('planning.department.quarter.plan', string='Quarter Plan', tracking=True)
    department_objective_detail_ids = fields.One2many('planning.department.quarter.plan.objective.detail', 'department_quarter_plan_objective_id', string='Objective Details', tracking=True)
    
    objective_id = fields.Many2one('planning.annual.objectives', string="Objective", required=True, tracking=True)
    kpi_id = fields.Many2one('planning.key.performance.indicators', string="Key Performance Indicator", required=True, tracking=True)

    available_kpi_ids = fields.Many2many(
        'planning.key.performance.indicators',
        compute="_compute_available_kpi_ids",
        store=False,
        string="Available KPIs",
        tracking=True
    )
    
    available_objective_ids = fields.Many2many(
        'planning.annual.objectives',
        compute="_compute_available_objective_ids",
        store=False,
        string="Available Objectives",
        tracking=True
    )

    quarter_target = fields.Float(string='Quarter Target', required=True, tracking=True)
    
    @api.depends('objective_id', 'department_quarter_plan_id')
    def _compute_available_objective_ids(self):
        for rec in self:
            if rec.department_quarter_plan_id:
                all_objectives = self.env['planning.annual.objectives'].search([('id', 'in', rec.department_quarter_plan_id.strategic_plan_id.strategic_plan_line_ids.strategic_plan_line_objective_ids.mapped('annual_objective_id.id'))])
                used_kpis = rec.department_quarter_plan_id.department_plan_quarter_objective_ids.mapped('kpi_id')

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


    @api.depends('objective_id', 'department_quarter_plan_id')
    def _compute_available_kpi_ids(self):
        for rec in self:
            if rec.objective_id:
                all_kpi = self.env['planning.key.performance.indicators'].search([('annual_objective_id', '=', rec.objective_id.id)])
                used_kpi = rec.department_quarter_plan_id.department_plan_quarter_objective_ids.mapped('kpi_id')
                rec.available_kpi_ids = all_kpi - used_kpi
            else:
                rec.available_kpi_ids = False
    

    @api.onchange('quarter_target')
    def _onchange_quarter_target(self):
        if self.quarter_target and self.quarter_target < 0:
            raise ValidationError(_('The quarter target must be non negative'))
        if self.department_quarter_plan_id and self.quarter_target:
            total_target = sum(self.department_quarter_plan_id.department_plan_quarter_objective_ids.mapped('quarter_target'))
            if total_target > 100:
                raise ValidationError(_('The total quarter target must not exceed 100.'))

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
# --------------------------
# Department Quarter Plan Objective Detail
# --------------------------
class DepartmentQuarterPlanObjectiveDetail(models.Model):
    _name = 'planning.department.quarter.plan.objective.detail'
    _description = 'Department Quarter Plan Objective Detail'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'major_activity'

    department_quarter_plan_objective_id = fields.Many2one('planning.department.quarter.plan.objective', string='Objective', tracking=True)
    department_detail_quarter_plan_ids = fields.One2many('planning.department.quarter.plan.objective.detail.activity', 'objective_detail_id', string='Detail Activities', tracking=True)
    major_activity = fields.Char(string='Major Activity', required=True, tracking=True)
    total_weight = fields.Float(string='Total Weight', compute='_compute_total_weight', store=True, tracking=True)

    @api.depends('department_detail_quarter_plan_ids.weight')
    def _compute_total_weight(self):
        for rec in self:
            # Compute the total weight for the current record
            rec.total_weight = sum(rec.department_detail_quarter_plan_ids.mapped('weight'))

        # Validate total weight against quarter_target after computation
        for rec in self:
            if rec.department_quarter_plan_objective_id:
                sub_total = sum(rec.department_quarter_plan_objective_id.department_objective_detail_ids.mapped('total_weight'))
                if sub_total > rec.department_quarter_plan_objective_id.quarter_target:
                    raise ValidationError(_('The total sub weight exceeds the quarter target for objective %s.') % rec.department_quarter_plan_objective_id.kpi_id.name)

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
        
# --------------------------
# Department Quarter Plan Objective Detail Activity
# --------------------------
class DepartmentQuarterPlanObjectiveDetailActivity(models.Model):
    _name = 'planning.department.quarter.plan.objective.detail.activity'
    _description = 'Department Quarter Plan Objective Detail Activity'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    objective_detail_id = fields.Many2one('planning.department.quarter.plan.objective.detail', string='Objective Detail', tracking=True)
    detail_activity = fields.Html(string='Detail Activity', required=True)
    weight = fields.Float(string='Weight', required=True, tracking=True)
    
    @api.onchange('weight')
    def _onchange_weight(self):
        if self.weight and self.weight < 0:
            raise ValidationError(_("The weight must be non-negative"))

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }