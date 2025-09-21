# In models/planning_revision.py

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

# Inherit the original model to add revision functionality
class StrategicPlan(models.Model):
    _inherit = 'planning.strategic.plan'

    revision_ids = fields.One2many('planning.strategic.plan.revision', 'original_plan_id', string='Revisions', readonly=True, tracking=True)
    version = fields.Char(
        string="Version",
        readonly=True,
        tracking=True,
        compute='_compute_version',
        store=True,
        help="Current version of the plan, reflecting the latest revision (e.g., Version 001)."
    )
    
    @api.depends('revision_ids')
    def _compute_version(self):
        for plan in self:
            if plan.revision_ids:
                # Extract the numeric part of the revision name and find the maximum
                max_revision = len(plan.revision_ids)
                plan.version = f"Version {max_revision:03d}"
            else:
                plan.version = "Version 000"
    
    def action_revise(self):
        self.ensure_one()
        if self.state != 'approved':
            raise ValidationError(_("Only Approved Plans can be revised."))
        if not self.env.user.has_group('user_group.group_planning_directorate'):
            raise ValidationError(_("Only Planning Directorate can revise the Plan."))

        # Prepare vals for the new revision
        vals = {
            'original_plan_id': self.id,
            'name': f"Revision of {self.name} - {fields.Datetime.now()}",
            'year': self.year,
            'date': fields.Date.today(),
            'version': self.version,
            'description': self.description,
            'attachment_ids': [(6, 0, self.attachment_ids.ids)],
            'created_by': self.env.user.id,
            'created_at': fields.Datetime.now(),
        }
        revision = self.env['planning.strategic.plan.revision'].create(vals)

        # Copy strategic plan lines
        for line in self.strategic_plan_line_ids:
            line_vals = {
                'revision_plan_id': revision.id,
                'theme_id': line.theme_id.id,
                'weight': line.weight,
                'total_sub_weight': line.total_sub_weight,
            }
            new_line = self.env['planning.strategic.plan.line.revision'].create(line_vals)

            # Copy objectives
            for obj in line.strategic_plan_line_objective_ids:
                obj_vals = {
                    'revision_plan_line_id': new_line.id,
                    'annual_objective_id': obj.annual_objective_id.id,
                    'kpi_id': obj.kpi_id.id,
                    'last_year_weight': obj.last_year_weight,
                    'current_year_weight': obj.current_year_weight,
                    'first_quarter_target_weight': obj.first_quarter_target_weight,
                    'second_quarter_target_weight': obj.second_quarter_target_weight,
                    'third_quarter_target_weight': obj.third_quarter_target_weight,
                    'fourth_quarter_target_weight': obj.fourth_quarter_target_weight,
                    'total_target_weight': obj.total_target_weight,
                }
                self.env['planning.strategic.plan.line.objective.revision'].create(obj_vals)

        # Copy HR recruitment plans
        for rec in self.strategic_recruitment_plan_ids:
            rec_vals = {
                'revision_plan_id': revision.id,
                'job_position_id': rec.job_position_id.id,
                'number_of_recruitment': rec.number_of_recruitment,
                'gender': rec.gender,
                'employment_type': [(6, 0, rec.employment_type.ids)],
                'department_id': rec.department_id.id,
            }
            self.env['planning.hr.strategic.recruitment.plan.revision'].create(rec_vals)

        # Copy HR training plans
        for train in self.strategic_training_plan_ids:
            train_vals = {
                'revision_plan_id': revision.id,
                'department_id': train.department_id.id,
                'female_trainee': train.female_trainee,
                'male_trainee': train.male_trainee,
                'total_trainee': train.total_trainee,
                'term': train.term.id,
                'topic': train.topic,
                'description': train.description,
            }
            self.env['planning.hr.strategic.training.plan.revision'].create(train_vals)

        # Copy procurement item plans
        for proc in self.strategic_procurement_item_plan_ids:
            proc_vals = {
                'revision_plan_id': revision.id,
                'department_id': proc.department_id.id,
                'product_id': proc.product_id.id,
                'quantity': proc.quantity,
                'estimated_unit_price': proc.estimated_unit_price,
                'total_estimated_price': proc.total_estimated_price,
                'procurement_method': proc.procurement_method.id,
                'description': proc.description,
            }
            self.env['planning.procurement.annual.item.plan.revision'].create(proc_vals)

        # Notify user of successful revision
        self.env.user.notify_success(message="Revision created successfully")

        # Open the new revision form (read-only)
        self.state = 'draft'
    
    def action_planning_strategic_plan_revision(self):
        """
        Open the tree view of revisions related to the current strategic plan.
        """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Annual Plan Revision History'),
            'res_model': 'planning.strategic.plan.revision',
            'view_mode': 'list,form',
            'domain': [('original_plan_id', '=', self.id)],
            'context': {'default_original_plan_id': self.id},
            'target': 'current',
        }

# Revision model (read-only, no workflow)
class StrategicPlanRevision(models.Model):
    _name = 'planning.strategic.plan.revision'
    _description = "Strategic Plan Revision"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    original_plan_id = fields.Many2one('planning.strategic.plan', string="Original Plan", required=True, readonly=True, tracking=True)
    name = fields.Char(string="Revision Name", required=True, readonly=True, tracking=True)
    version = fields.Char(string="Version", readonly=True, tracking=True)
    year = fields.Char(string="Year", required=True, readonly=True, tracking=True)  # Changed to Char to avoid editable selection
    date = fields.Date(string="Date", required=True, readonly=True, tracking=True)
    created_by = fields.Many2one('res.users', string="Created By", readonly=True, tracking=True)
    created_at = fields.Datetime(string="Created At", readonly=True, tracking=True)
    strategic_plan_line_ids = fields.One2many('planning.strategic.plan.line.revision', 'revision_plan_id', string="Annual Plan Lines", readonly=True, tracking=True)
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments', readonly=True, tracking=True)
    description = fields.Html(string="Description", readonly=True)
    total_target = fields.Float(string="Total Target", readonly=True, tracking=True)

    strategic_recruitment_plan_ids = fields.One2many('planning.hr.strategic.recruitment.plan.revision', 'revision_plan_id', string="Strategic Recruitment Plan", readonly=True, tracking=True)
    strategic_training_plan_ids = fields.One2many('planning.hr.strategic.training.plan.revision', 'revision_plan_id', string="Strategic Training Plan", readonly=True, tracking=True)
    strategic_procurement_item_plan_ids = fields.One2many('planning.procurement.annual.item.plan.revision', 'revision_plan_id', string="Strategic Procurement Item Plan", readonly=True, tracking=True)
    
    def action_open_original_plan(self):
        """
        Open the form view of the original strategic plan linked to this revision.
        """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Original Strategic Plan'),
            'res_model': 'planning.strategic.plan',
            'res_id': self.original_plan_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

class StrategicPlanLineRevision(models.Model):
    _name = 'planning.strategic.plan.line.revision'
    _description = "Annual Plan Line Revision"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    revision_plan_id = fields.Many2one('planning.strategic.plan.revision', string="Annual Plan Revision", readonly=True, tracking=True)
    theme_id = fields.Many2one('planning.theme', string="Theme", readonly=True, tracking=True)
    weight = fields.Float(string="Weight(%)", readonly=True, tracking=True)
    strategic_plan_line_objective_ids = fields.One2many('planning.strategic.plan.line.objective.revision', 'revision_plan_line_id', string="Annual Plan Line Objectives", readonly=True, tracking=True)
    total_sub_weight = fields.Float(string="Total Sub Weight", readonly=True, tracking=True)

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

class StrategicPlanLineObjectiveRevision(models.Model):
    _name = 'planning.strategic.plan.line.objective.revision'
    _description = "Annual Plan Line Objective Revision"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    revision_plan_line_id = fields.Many2one('planning.strategic.plan.line.revision', string="Annual Plan Line Revision", readonly=True, tracking=True)
    theme_id = fields.Many2one('planning.theme', string="Theme", readonly=True, tracking=True)
    annual_objective_id = fields.Many2one('planning.annual.objectives', string="Annual Objective", readonly=True, tracking=True)
    kpi_id = fields.Many2one('planning.key.performance.indicators', string="Key Performance Indicator", readonly=True, tracking=True)
    last_year_weight = fields.Float(string="Last Year Performance(%)", readonly=True, tracking=True)
    current_year_weight = fields.Float(string="Current Year Plan(%)", readonly=True, tracking=True)
    first_quarter_target_weight = fields.Float(string="First Quarter Target(%)", readonly=True, tracking=True)
    second_quarter_target_weight = fields.Float(string="Second Quarter Target(%)", readonly=True, tracking=True)
    third_quarter_target_weight = fields.Float(string="Third Quarter Target(%)", readonly=True, tracking=True)
    fourth_quarter_target_weight = fields.Float(string="Fourth Quarter Target(%)", readonly=True, tracking=True)
    total_target_weight = fields.Float(string="Total Target Weight(%)", readonly=True, tracking=True)

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

class HRAnnualRecruitmentPlanRevision(models.Model):
    _name = 'planning.hr.strategic.recruitment.plan.revision'
    _description = 'HR Annual Recruitment Plan Revision'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    revision_plan_id = fields.Many2one('planning.strategic.plan.revision', string='Annual Plan Revision', readonly=True, tracking=True)
    job_position_id = fields.Many2one('hr.job', string='Job Position', readonly=True, tracking=True)
    number_of_recruitment = fields.Integer(string='Number of Recruitment', readonly=True, tracking=True)
    gender = fields.Selection(selection=[('any', 'Any'), ('male', 'Male'), ('female', 'Female')], string='Gender', readonly=True, tracking=True)
    employment_type = fields.Many2many('hr.contract.type', relation='hr_contract_recruit_revision_rel', string="Employment Type", readonly=True, tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', readonly=True, tracking=True)

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

class HRAnnualTrainingPlanRevision(models.Model):
    _name = 'planning.hr.strategic.training.plan.revision'
    _description = 'HR Annual Training Plan Revision'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    revision_plan_id = fields.Many2one('planning.strategic.plan.revision', string='Annual Plan Revision', readonly=True, tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', readonly=True, tracking=True)
    female_trainee = fields.Integer(string='Female Trainee', readonly=True, tracking=True)
    male_trainee = fields.Integer(string='Male Trainee', readonly=True, tracking=True)
    total_trainee = fields.Integer(string='Total Trainee', readonly=True, tracking=True)
    term = fields.Many2one('term.of.training', string="Training Term", readonly=True, tracking=True)
    topic = fields.Char(string='Topic', readonly=True, tracking=True)
    description = fields.Text(string="Description", readonly=True)

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

class ProcurementAnnualItemPlanRevision(models.Model):
    _name = 'planning.procurement.annual.item.plan.revision'
    _description = 'Procurement Annual Item Plan Revision'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    revision_plan_id = fields.Many2one('planning.strategic.plan.revision', string='Annual Plan Revision', readonly=True, tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', readonly=True, tracking=True)
    product_id = fields.Many2one('product.product', string='Product', readonly=True, tracking=True)
    quantity = fields.Float(string='Quantity', readonly=True, tracking=True)
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure', readonly=True, tracking=True)
    estimated_unit_price = fields.Float(string='Estimated Unit Price', readonly=True, tracking=True)
    total_estimated_price = fields.Float(string='Total Estimated Price', readonly=True, tracking=True)
    procurement_method = fields.Many2one('purchase.method.custom', string='Procurement Method', readonly=True, tracking=True)
    description = fields.Text(string='Description', readonly=True)

    def action_open_form(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }