from odoo import api, fields, models,_
from odoo.exceptions import ValidationError


class HRPayGradeConfig(models.Model):
    _name = "hr.pay.grade.config"
    _description = "Pay Grade Configuration"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    min_grade = fields.Integer(
        string="Minimum Grade",
        required=True,
        default=1,
        help="The minimum pay grade level allowed.",
        tracking=True,
    )
    max_grade = fields.Integer(
        string="Maximum Grade",
        required=True,
        default=16,
        help="The maximum pay grade level allowed.",
        tracking=True,
    )

    @api.constrains("min_grade", "max_grade")
    def _check_grade_range(self):
        for record in self:
            if record.min_grade <= 0:
                raise ValidationError("Minimum grade must be a positive number.")
            if record.max_grade <= 0:
                raise ValidationError("Maximum grade must be a positive number.")
            if record.min_grade >= record.max_grade:
                raise ValidationError("Minimum grade must be less than maximum grade.")

    @api.model
    def create(self, vals):
        if self.search_count([]) > 0:
            raise ValidationError("Only one pay grade configuration record is allowed.")
        return super(HRPayGradeConfig, self).create(vals)


class HrPayGrade(models.Model):
    _name = "hr.pay.grade"
    _description = "Pay Grade"
    _inherit = ['mail.thread']
    _rec_name = "title"
    
    def _get_grade_selection(self):
        """Dynamically compute the selection values for the name field based on hr.pay.grade.config."""
        config = self.env['hr.pay.grade.config'].search([], limit=1)
        if not config:
            return [(str(i), f"Grade {i}") for i in range(1, 17)]
        return [(str(i), f"Grade {i}") for i in range(config.min_grade, config.max_grade + 1)]

    @api.model
    def _get_next_grade(self):
        """Get the next available grade based on hr.pay.grade.config range."""
        config = self.env['hr.pay.grade.config'].search([], limit=1)
        if not config:
            all_grades = set(range(1, 17))  # Default range if no config
        else:
            all_grades = set(range(config.min_grade, config.max_grade + 1))
        used_grades = set(
            int(grade.name) for grade in self.env['hr.pay.grade'].search([])
        )
        available_grades = sorted(all_grades - used_grades)
        if not available_grades:
            raise ValidationError(_("All required Grades are Registered."))
        return str(available_grades[0]) if available_grades else False

    title = fields.Char(
        string="Title",
        required=True,
        help="The title of the pay grade.",
        compute="_compute_title",
        store=True,
    )
    name = fields.Selection(
        selection="_get_grade_selection",
        string="Grade",
        required=True,
        help="The pay grade. Automatically assigned based on configuration.",
        tracking=True,
        readonly=True,
        default=lambda self: self._get_next_grade(),
    )
    base_salary = fields.Float(
        string="Base Salary",
        required=True,
        tracking=True,
    )
    ceiling_salary = fields.Float(
        string="Ceiling Salary",
        required=True,
        tracking=True,
    )
    increment_steps = fields.One2many(
        "hr.pay.grade.increment",
        "pay_grade_id",
        string="Increment Steps",
        tracking=True,
    )
    job_ids = fields.Many2many(
        "hr.job",
        string="Job Positions",
        tracking=True,
    )
    assigned_job_ids = fields.Many2many(
        "hr.job",
        compute="_compute_assigned_job_ids",
        store=False,
        string="Other Assigned Jobs",
    )

    _sql_constraints = [
        ("grade_unique", "unique(name)", "This pay grade is already in use."),
    ]

    
    @api.depends('name')
    def _compute_title(self):
        for record in self:
            if record.name:
                record.title = f"Grade {record.name}"
            else:
                record.title = "Pay Grade"
                
                
    def name_get(self):
        return [(record.id, f"Pay Grade {record.name}") for record in self]

    @api.constrains("base_salary", "ceiling_salary")
    def _check_salary_range(self):
        for record in self:
            if record.base_salary <= 0:
                raise ValidationError("Base salary must be a positive number.")
            if record.ceiling_salary <= 0:
                raise ValidationError("Ceiling salary must be a positive number.")
            if record.base_salary >= record.ceiling_salary:
                raise ValidationError("Base salary must be less than ceiling salary.")

    @api.depends("job_ids")
    def _compute_assigned_job_ids(self):
        all_assigned_jobs = self.env['hr.pay.grade'].search([('id', '!=', self.id)]).mapped("job_ids")
        for record in self:
            record.assigned_job_ids = all_assigned_jobs - record.job_ids

    @api.model
    def create(self, vals_list):
        if not isinstance(vals_list, list):
            raise ValidationError("Invalid input: Expected a list of dictionaries.")
        for vals in vals_list:
            if not isinstance(vals, dict):
                raise ValidationError("Invalid input: Expected a dictionary of values.")
            if not vals.get("name"):
                next_grade = self._get_next_grade()
                if not next_grade:
                    raise ValidationError("No available pay grades left (1-16).")
            vals["name"] = next_grade
        return super(HrPayGrade, self).create(vals_list)

    def action_create_steps(self):
        for record in self:
            existing_steps = record.increment_steps.mapped("increment")
            base_salary = record.base_salary
            ceiling_salary = record.ceiling_salary
            num_steps = 9
            if base_salary >= ceiling_salary:
                raise ValidationError("Base salary must be less than ceiling salary.")
            step_size = (ceiling_salary - base_salary) / (num_steps+1) if num_steps > 1 else 0
            increment_vals = [
                {
                    'pay_grade_id': record.id,
                    'increment': str(i),
                    'salary': round(base_salary + (i) * step_size, 2)
                } for i in range(1, num_steps + 1) if str(i) not in existing_steps
            ]
            self.env['hr.pay.grade.increment'].create(increment_vals)
        return True

    @api.onchange('increment_steps')
    def _onchange_increment_steps(self):
        for record in self:
            if record.increment_steps:
                min_salary = min(record.increment_steps.mapped('salary'), default=record.base_salary)
                max_salary = max(record.increment_steps.mapped('salary'), default=record.ceiling_salary)
                if min_salary < record.base_salary:
                    record.base_salary = min_salary
                if max_salary > record.ceiling_salary:
                    record.ceiling_salary = max_salary