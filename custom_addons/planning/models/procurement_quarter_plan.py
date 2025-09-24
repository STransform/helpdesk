from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class ProcurementQuarterPlan(models.Model):
    _name = 'planning.procurement.quarter.plan'
    _description = 'Procurement Quarter Plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    def _get_list_of_year(self):
        current_year = fields.Date.today().year
        return [(str(y), str(y)) for y in range(current_year - 2, current_year + 5)]

    strategic_plan_id = fields.Many2one('planning.strategic.plan', string='Annual Plan', required=True, tracking=True)
    name = fields.Char(string='Name', compute='_compute_name', tracking=True)
    year = fields.Selection(string='Year', tracking=True, related='strategic_plan_id.year', store=True)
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
            ('submitted', 'Submitted'),
            ('planning_approved','Planning Approved'),
            ('approved', 'Approved'),
            ('rejected','Rejected')],
        string='Status', required=True, default='draft', tracking=True)

    procurement_quarter_plan_objective_ids = fields.One2many(
        'planning.procurement.quarter.plan.objective', 'procurement_quarter_plan_id',
        string='Procurement Quarter Plan Objectives', tracking=True)

    procurement_quarter_item_ids = fields.One2many(
        'planning.procurement.quarter.item', 'procurement_quarter_plan_id',
        string='Procurement Items', tracking=True)

    attachment_ids = fields.Many2many('ir.attachment', string='Attachments', tracking=True)
    description = fields.Html(string="Description")

    rejection_reason_planning = fields.Text(string="Planning Directorate Rejection Reason", tracking=True, readonly=True)
    rejection_reason_ceo = fields.Text(string="CEO Rejection Reason", tracking=True, readonly=True)

    annual_plan_id = fields.Many2one(
        'planning.procurement.annual.plan',
        string="Annual procurement Plan",
        tracking=True
    )
    
    _sql_constraints  = [
        ('unique_quarter_plan_procurement', 'unique(year, quarter)', 'The procurement quarter plan must be unique per year and quarter!'),
    ]

    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    @api.onchange('start_date','end_date')
    def _onchange_start_end_date(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError(_('The start date must be before the end date.'))

    @api.depends('start_date','end_date')
    def _validate_start_end_date(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError(_('The start date must be before the end date.'))

    @api.constrains('start_date', 'end_date')
    def _check_date_overlap(self):
        for record in self:
            overlapping_records = self.search([
                ('id', '!=', record.id),
                ('start_date', '<=', record.end_date),
                ('end_date', '>=', record.start_date)
            ])
            if overlapping_records:
                raise ValidationError(_('There is an overlapping procurement quarter plan.'))

    @api.depends('year', 'quarter')
    def _compute_name(self):
        for record in self:
            record.name = f"Procurement Plan {record.year} - {record.quarter}"

    def action_submit(self):
        self.ensure_one()
        if self.state != 'draft':
            raise ValidationError(_("Only Plans in Draft state can be submitted"))
        # restrict group to procurement or procurement manager if you have such groups
        if not self.env.user.has_group('user_group.group_procurement_manager') and not self.env.user.has_group('user_group.group_procurement'):
            raise ValidationError(_("Only Procurement Department can Submit the Plan"))

        self.state = 'submitted'
        message = f"Procurement Department submitted the {self.year} {self.quarter} plan"
        title = "Procurement Quarter Plan Submitted"
        planning_user = self.env.ref('user_group.group_planning_directorate').users

        for user in planning_user:
            self.send_notification(message=message,user=user,title=title,model=self._name,res_id=self.id)
            user.notify_success(title=title,message=message)
        self.env.user.notify_success(message="procurement plan submitted successfully")

    def action_planning_approve(self):
        self.ensure_one()
        if self.state != 'submitted':
            raise ValidationError(_("Only Plans in Submitted state can be approved"))
        if not self.env.user.has_group('user_group.group_planning_directorate'):
            raise ValidationError(_("Only Planning Directorate can Approve the Plan"))

        self.state = 'planning_approved'
        message = f"Planning Directorate approved the {self.year} {self.quarter} procurement plan"
        title = "Procurement Quarter Plan Approved by Planning Directorate"
        procurement_users = self.env.ref('user_group.group_procurement_manager').users
        ceo_user = self.env.ref('user_group.group_ceo').users

        for user in procurement_users:
            self.send_notification(message=message,user=user,title=title,model=self._name,res_id=self.id)
            user.notify_success(title=title,message=message)
        for user in ceo_user:
            self.send_notification(message=message,user=user,title=title,model=self._name,res_id=self.id)
            user.notify_success(title=title,message=message)

        self.env.user.notify_success(message="procurement plan approved successfully")

    def action_approve(self):
        self.ensure_one()
        if self.state != 'planning_approved':
            raise ValidationError(_("Only Plans in Planning Approved state can be approved"))
        if not self.env.user.has_group('user_group.group_ceo'):
            raise ValidationError(_("Only CEO can Approve the Plan"))

        annual_plan = self.env['planning.procurement.annual.plan'].search([('year', '=', self.year)], limit=1)
        
        if annual_plan:
            self.annual_plan_id = annual_plan.id
            
        self.state = 'approved'
        message = f"CEO approved the {self.year} {self.quarter} procurement plan"
        title = "Procurement Quarter Plan Approved by CEO"
        procurement_users = self.env.ref('user_group.group_procurement_manager').users
        planning_user = self.env.ref('user_group.group_planning_directorate').users

        for user in procurement_users:
            self.send_notification(message=message,user=user,title=title,model=self._name,res_id=self.id)
            user.notify_success(title=title,message=message)
        for user in planning_user:
            self.send_notification(message=message,user=user,title=title,model=self._name,res_id=self.id)
            user.notify_success(title=title,message=message)

        self.env.user.notify_success(message="procurement plan approved successfully")

    def action_set_to_draft(self):
        self.ensure_one()
        if self.state != 'rejected':
            raise ValidationError(_("Only Plans in Rejected state can be set to draft"))
        if not self.env.user.has_group('user_group.group_procurement'):
            raise ValidationError(_("Only Procurement Department can set the Plan to Draft"))

        self.state = 'draft'

    def action_reject(self):
        self.ensure_one()
        if self.state not in ['submitted', 'planning_approved']:
            raise ValidationError(_("Only Submitted or Planning Approved Plans can be rejected"))

        return {
            'name': _('Reject Procurement Quarter Plan'),
            'type': 'ir.actions.act_window',
            'res_model': 'planning.procurement.quarter.plan.reject.wizard',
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


class ProcurementQuarterPlanObjective(models.Model):
    _name = 'planning.procurement.quarter.plan.objective'
    _description = 'Procurement Quarter Plan Objective'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    procurement_quarter_plan_id = fields.Many2one('planning.procurement.quarter.plan', string='Procurement Quarter Plan', tracking=True)
    procurement_quarter_plan_objective_detail_ids = fields.One2many(
        'planning.procurement.quarter.plan.objective.detail', 'procurement_quarter_plan_objective_id',
        string='Procurement Quarter Plan Objective Details', tracking=True)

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
        store=False,
        string="Available KPIs", tracking=True
    )

    available_objective_ids = fields.Many2many(
        'planning.annual.objectives',
        compute="_compute_available_objective_ids",
        store=False,
        string="Available Objectives", tracking=True
    )

    quarter_target = fields.Float(string='Quarter Target', required=True, tracking=True)

    @api.depends('objective_id','procurement_quarter_plan_id')
    def _compute_available_objective_ids(self):
        for rec in self:
            if rec.procurement_quarter_plan_id:
                strategic = rec.procurement_quarter_plan_id.strategic_plan_id
                all_objectives = self.env['planning.annual.objectives'].search([('id', 'in', strategic.strategic_plan_line_ids.strategic_plan_line_objective_ids.mapped('annual_objective_id.id'))])
                used_kpis = rec.procurement_quarter_plan_id.procurement_quarter_plan_objective_ids.mapped('kpi_id')

                available_objectives = []
                for obj in all_objectives:
                    obj_kpis = obj.key_performance_indicator_id
                    if any(kpi not in used_kpis for kpi in obj_kpis):
                        available_objectives.append(obj.id)

                rec.available_objective_ids = [(6, 0, available_objectives)]
            else:
                rec.available_objective_ids = [(6, 0, [])]

    @api.depends('objective_id','procurement_quarter_plan_id')
    def _compute_available_kpi_ids(self):
        for rec in self:
            if rec.objective_id:
                all_kpi = self.env['planning.key.performance.indicators'].search([('annual_objective_id', '=', rec.objective_id.id)])
                used_kpi = rec.procurement_quarter_plan_id.procurement_quarter_plan_objective_ids.mapped('kpi_id')
                rec.available_kpi_ids = all_kpi - used_kpi
            else:
                rec.available_kpi_ids = False

    @api.onchange('quarter_target')
    def _onchange_quarter_target(self):
        if self.quarter_target and self.quarter_target < 0:
            raise ValidationError(_('The quarter target must be non negative'))
        if self.procurement_quarter_plan_id and self.quarter_target:
            total_target = sum(self.procurement_quarter_plan_id.procurement_quarter_plan_objective_ids.mapped('quarter_target'))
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


class ProcurementQuarterPlanObjectiveDetail(models.Model):
    _name = 'planning.procurement.quarter.plan.objective.detail'
    _description = 'Procurement Quarter Plan Objective Detail'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    procurement_detail_quarter_plan_ids = fields.One2many('planning.procurement.quarter.plan.objective.detail.activity', 'procurement_quarter_plan_objective_detail_id', string='Detail Activities', tracking=True)
    procurement_quarter_plan_objective_id = fields.Many2one('planning.procurement.quarter.plan.objective', string='Procurement Quarter Plan Objective', tracking=True)
    major_activity = fields.Char(string='Major Activity', required=True, tracking=True)
    total_weight = fields.Float(string='Total Weight', compute='_compute_total_weight', store=True, tracking=True)

    @api.depends('procurement_detail_quarter_plan_ids.weight')
    def _compute_total_weight(self):
        for record in self:
            # Compute the total weight for the current record
            record.total_weight = sum(record.procurement_detail_quarter_plan_ids.mapped('weight'))

        # Validate total weight against quarter_target after computation
        for record in self:
            if record.procurement_quarter_plan_objective_id:
                sub_total = sum(record.procurement_quarter_plan_objective_id.procurement_quarter_plan_objective_detail_ids.mapped('total_weight'))
                if sub_total > record.procurement_quarter_plan_objective_id.quarter_target:
                    raise ValidationError(_('The total sub weight exceeds the quarter target for objective %s.') % record.procurement_quarter_plan_objective_id.kpi_id.name)

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }


class ProcurementQuarterPlanObjectiveDetailActivity(models.Model):
    _name = 'planning.procurement.quarter.plan.objective.detail.activity'
    _description = 'Procurement Quarter Plan Objective Detail Activity'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    procurement_quarter_plan_objective_detail_id = fields.Many2one('planning.procurement.quarter.plan.objective.detail', string='Procurement Quarter Plan Objective Detail', tracking=True)
    detail_activity = fields.Html(string='Detail Activity', required=True)
    weight = fields.Float(string='Weight', required=True, tracking=True)

    @api.onchange('weight')
    def _onchange_weight(self):
        if self.weight and self.weight < 0:
            raise ValidationError(_("The weight must be non negative"))

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

class ProcurementQuarterItem(models.Model):
    _name = 'planning.procurement.quarter.item'
    _description = 'Procurement Quarter Item'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    procurement_quarter_plan_id = fields.Many2one('planning.procurement.quarter.plan', string='Procurement Quarter Plan', tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', required=True, tracking=True)
    product_id = fields.Many2one('product.product', string='Product', required=True, tracking=True)
    quantity = fields.Integer(string='Quantity', required=True, default=1, tracking=True)
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit of Measure', readonly=True)
    estimated_unit_price = fields.Float(string='Estimated Unit Price', required=True, default=0.0, tracking=True)
    total_estimated_price = fields.Float(string='Total Estimated Price', compute='_compute_total_estimated_price', store=True, tracking=True)
    procurement_method = fields.Many2one('purchase.method.custom', string='Procurement Method', required=True, tracking=True)
    
    note = fields.Text(string='Note', tracking=True)

    _sql_constraints = [
        ('unique_product_per_plan', 'unique(product_id, procurement_quarter_plan_id)', 'A procurement item for this product already exists in this quarter plan.')
    ]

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