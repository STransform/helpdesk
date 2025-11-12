from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import datetime


class PerformanceEvaluationSchedule(models.Model):
    _name = 'performance.evaluation.schedule'
    _description = 'Performance Evaluation Schedule'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    def _get_academic_year_selection(self):
        current_year = datetime.now().year
        return [
            (f"{y}-{y+1}", f"{y}-{y+1}") for y in range(current_year - 4, current_year + 1)
        ]

    name = fields.Char(
        string='Schedule Name',
        compute='_compute_name',
        store=True,
        help='Name of the evaluation schedule'
    )
    year = fields.Selection(
        selection='_get_academic_year_selection',
        string='Year',
        default=lambda self: f"{datetime.now().year - 1}-{datetime.now().year}",
        required=True,
        tracking=True,
        help='Academic year for the evaluation schedule'
    )
    start_date = fields.Date(
        string='Start Date',
        required=True,
        tracking=True,
        help='Start date of the evaluation period'
    )
    end_date = fields.Date(
        string='End Date',
        required=True,
        tracking=True,
        help='End date of the evaluation period'
    )
    deadline = fields.Date(
        string='Submission Deadline',
        required=True,
        tracking=True,
        help='Deadline for submitting evaluations'
    )
    department_id = fields.Many2one(
        'hr.department',
        string='Department',
        required=False,
        tracking=True,
        help='Department for which the evaluation is scheduled',
        store=False
    )
    employee_ids = fields.Many2many(
        'hr.employee',
        string='Employees',
        required=True,
        tracking=True,
        help='Employees to be evaluated in this schedule'
    )
    
    performance_type_id = fields.Many2one(
        'performance.type',
        string='Performance Type',
        required=True,
        tracking=True,
        help='Type of performance evaluation'
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('active', 'Active'),
            ('closed', 'Closed'),
        ],
        string='Status',
        default='draft',
        tracking=True,
        help='Current state of the evaluation schedule'
    )
    evaluations_created = fields.Boolean(
        string='Evaluations Created',
        default=False,
        help='Indicates if evaluations have been created for this schedule'
    )

    # ------------------------------------------------------------
    # ONCHANGE: Auto-load employees based on performance type
    # ------------------------------------------------------------
    @api.onchange('performance_type_id', 'department_id')
    def _onchange_performance_type(self):
        """Auto-load employees from configuration when type (and optionally department) changes.

        Uses the new data-driven `performance.type` records instead of a hard-coded selection.
        """
        for record in self:
            if not record.performance_type_id:
                record.employee_ids = [(5, 0, 0)]  # Clear
                continue

            domain = [
                ('performance_type_id', '=', record.performance_type_id.id),
                ('active', '=', True)
            ]
            # Only apply this if your config model includes department_id
            if record.department_id and 'department_id' in self.env['performance.type.config']._fields:
                domain.append(('department_id', '=', record.department_id))

            config = self.env['performance.type.config'].search(domain, limit=1)

            if config:
                record.employee_ids = [(6, 0, config.employee_ids.ids)]
            else:
                record.employee_ids = [(5, 0, 0)]
                return {
                    'warning': {
                        'title': _('No Configuration Found'),
                        'message': _('No configuration found for this performance type. Please create one first.')
                    }
                }

    # ------------------------------------------------------------
    # CREATE OVERRIDE: Persist employees on save
    # ------------------------------------------------------------
    @api.model
    def create(self, vals):
        # Populate employee_ids from performance.type.config when not provided
        if vals.get('performance_type_id') and not vals.get('employee_ids'):
            domain = [
                ('performance_type_id', '=', vals['performance_type_id']),
                ('active', '=', True)
            ]
            if vals.get('department_id') and 'department_id' in self.env['performance.type.config']._fields:
                domain.append(('department_id', '=', vals['department_id']))

            config = self.env['performance.type.config'].search(domain, limit=1)
            if config:
                vals['employee_ids'] = [(6, 0, config.employee_ids.ids)]

        return super().create(vals)

    def write(self, vals):
        """
        Persist employee_ids when performance_type or department_id changes from the UI.

        The web client runs the @api.onchange and updates the M2M on-screen, but
        depending on what the client sends in `vals` the server may not receive
        `employee_ids`. The create() override already handles the create path;
        this write() ensures updates are persisted when the user changes
        `performance_type` or `department_id` on an existing schedule.
        """
        # First perform the normal write
        result = super(PerformanceEvaluationSchedule, self).write(vals)

        # If the client explicitly provided employee_ids, nothing to do.
        if 'employee_ids' in vals:
            return result

        # If performance_type or department_id changed (or included in vals), recompute employees
        if any(k in vals for k in ('performance_type_id', 'department_id')):
            for rec in self:
                # If no type, clear employees
                if not rec.performance_type_id:
                    # use super to write explicit employee_ids so this method won't loop
                    super(PerformanceEvaluationSchedule, rec).write({'employee_ids': [(5, 0, 0)]})
                    continue

                domain = [
                    ('performance_type_id', '=', rec.performance_type_id.id),
                    ('active', '=', True),
                ]
                if rec.department_id and 'department_id' in self.env['performance.type.config']._fields:
                    domain.append(('department_id', '=', rec.department_id.id))

                config = self.env['performance.type.config'].search(domain, limit=1)
                if config:
                    super(PerformanceEvaluationSchedule, rec).write({'employee_ids': [(6, 0, config.employee_ids.ids)]})
                else:
                    super(PerformanceEvaluationSchedule, rec).write({'employee_ids': [(5, 0, 0)]})

        return result

    # ------------------------------------------------------------
    # COMPUTE: Auto name generation
    # ------------------------------------------------------------
    @api.depends('start_date', 'end_date', 'performance_type_id')
    def _compute_name(self):
        for record in self:
            if record.start_date and record.end_date:
                months = self._diff_month(record.start_date, record.end_date)
                record.name = (
                    f"Performance Evaluation from {record.start_date.month}/{record.start_date.year} "
                    f"to {record.end_date.month}/{record.end_date.year} ({months} months) "
                    f"for Performance Type {record.performance_type_id.name if record.performance_type_id else ''}"
                )
            else:
                record.name = "Performance Evaluation"

    def _diff_month(self, date1, date2):
        return (date2.year - date1.year) * 12 + date2.month - date1.month


    @api.constrains('year', 'performance_type_id')
    def _check_max_two_schedules_per_performance_type_per_year(self):
        for record in self:
            # count other schedules with same year and performance_type
            existing = self.search_count([
                ('year', '=', record.year),
                ('performance_type_id', '=', record.performance_type_id.id if record.performance_type_id else False),
                ('id', '!=', record.id),
            ])
            if existing >= 2:
                # get human readable label for performance_type (from related record)
                perf_label = record.performance_type_id.name if record.performance_type_id else _('(No type)')
                raise ValidationError(
                    _("Only two evaluation schedules are allowed for performance type '%s' in the year %s.")
                    % (perf_label, record.year)
                )

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for record in self:
            if record.end_date and record.start_date and record.end_date < record.start_date:
                raise ValidationError(_("'End Date' cannot be earlier than 'Start Date'."))
            if record.end_date and record.start_date and self._diff_month(record.start_date, record.end_date) > 12:
                raise ValidationError(_("Evaluation period cannot exceed 1 year."))

    @api.model
    def send_notification(self, message, user, title, model, res_id, action_id=None):
        # normalize user -> id
        user_id = None
        if user:
            user_id = user.id if hasattr(user, 'id') else int(user)
        vals = {
            'title': title,
            'message': message,
            'user_id': user.id if hasattr(user, 'id') else user,
            'action_model': model,
            'action_res_id': res_id,
        }
        if action_id:
            vals['action_id'] = action_id
        # create with sudo to avoid permission issues for system notifications
        try:
            return self.env['custom.notification'].sudo().create(vals)
        except Exception:
        # fail silently (or log) so main flow isn't interrupted
            return False


    def action_schedule(self):
        """Activate the schedule and create evaluation records for employees."""
        employees = self.employee_ids
        action = self.env.ref('performance_evaluation.action_performance_evaluation', raise_if_not_found=False)
        action_id = action.id if action else False

        for employee in employees:
            evaluation = self.env['performance.evaluation'].create({
                'schedule_id': self.id,
                'employee_id': employee.id,
                'start_date': self.start_date,
                'end_date': self.end_date,
                'performance_type_id': self.performance_type_id.id,
            })
            # notify manager   
            if employee.parent_id.user_id:
                message = f"New Performance Evaluation to be submitted for Employee {employee.name}"
                title = "New Performance Evaluation to be submitted"
                self.send_notification(
                    message=message,
                    user=employee.parent_id.user_id,
                    title=title,
                    model='performance.evaluation',
                    res_id=evaluation.id,
                    action_id=action_id,
                )
                # server-side: post a message on the manager's partner (no notify_* call on user)
                partner = employee.parent_id.user_id.partner_id
                if partner:
                    partner.sudo().message_post(body=f"<b>{title}</b><br/>{message}")

            # notify employee
            if employee.user_id:
                emp_message = f"A performance evaluation has been scheduled for you ({self.start_date} to {self.end_date})."
                emp_title = "Performance Evaluation Scheduled"
                self.send_notification(
                    message=emp_message,
                    user=employee.user_id,
                    title=emp_title,
                    model='performance.evaluation',
                    res_id=evaluation.id,
                    action_id=action_id,
                )
                emp_partner = employee.user_id.partner_id
                if emp_partner:
                    emp_partner.sudo().message_post(body=f"<b>{emp_title}</b><br/>{emp_message}")

        # post schedule notification
        self.message_post(body="Evaluations have been created successfully.")
        self.state = 'active'
        self.evaluations_created = True

    def action_close(self):
        """Close the schedule when evaluations are completed."""
        self.state = 'closed'




class PerformanceEvaluation(models.Model):
    _name = 'performance.evaluation'
    _description = 'Performance Evaluation'
    _rec_name = 'employee_id'
    _order = 'create_date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    
    schedule_id = fields.Many2one(
        'performance.evaluation.schedule',
        string="Schedule",
        tracking=True,
        ondelete="cascade",
        help='The evaluation schedule this evaluation belongs to'
    )
    employee_id = fields.Many2one(
        'hr.employee',
        string='Employee',
        required=True,
        help='The employee being evaluated',
        tracking=True
    )
    department_id = fields.Many2one(
        'hr.department',
        string='Department',
        related='employee_id.department_id',
        store=False,
        help='Department of the employee',
        tracking=True
    )
    job_id = fields.Many2one(
        'hr.job',
        string='Job Position',
        related='employee_id.job_id',
        store=True,
        help='Job position of the employee',
        tracking=True
    )
    start_date = fields.Date(
        string='Start Date',
        required=True,
        help='Start of the evaluation period',
        tracking=True
    )
    end_date = fields.Date(
        string='End Date',
        required=True,
        help='End of the evaluation period',
        tracking=True
    )
    performance_type_id = fields.Many2one(
        'performance.type',
        string='Performance Type',
        required=True,
        tracking=True,
        help='Type of performance evaluation'
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('submitted', 'Submitted'),
            ('evaluated', 'Evaluated'),
            ('approved', 'Approved'),
            ('employee_accepted', 'Employee Accepted'),
            ('rejected', 'Rejected')
        ],
        string='Status',
        default='draft',
        help='Current state of the evaluation',
        tracking=True
    )
    task_evaluations = fields.One2many(
        'performance.task.evaluation',
        'evaluation_id',
        string='Task Evaluations',
        help='List of task evaluations associated with this performance evaluation',
        tracking=True
    )
    characteristic_evaluations = fields.One2many(
        'performance.characteristic.evaluation',
        'evaluation_id',
        string='Characteristic Evaluations',
        help='List of characteristic evaluations associated with this performance evaluation',
        tracking=True
    )
    total_score = fields.Float(
        string='Total Score',
        compute='_compute_total_score',
        store=True,
        help='Total score (70% tasks + 30% characteristics)',
        tracking=True
    )
    total_task_score = fields.Float(
        string='Total Task Score',
        compute='_compute_total_task_score',
        store=True,
        help='Total score from task evaluations (70%)',
        tracking=True
    )
    total_characteristic_score = fields.Float(
        string='Total Characteristic Score',
        compute='_compute_total_characteristic_score',
        store=True,
        help='Total score from characteristic evaluations (30%)',
        tracking=True
    )
    manager_id = fields.Many2one(
        'hr.employee',
        related='employee_id.parent_id',
        string='Manager',
        required=True,
        help='Immediate manager of the employee being evaluated',
        tracking=True
    )
    manager_comments = fields.Text(
        string='Manager Comments',
        help='Comments provided by the immediate manager',
        tracking=True
    )
    ceo_comments = fields.Text(
        string='CEO/Director Comments',
        help='Comments provided by the CEO or Director during approval/rejection',
        tracking=True
    )
    employee_comments = fields.Text(
        string='Employee Comments',
        help='Comments provided by the employee being evaluated',
        tracking=True
    )
    rejection_reason = fields.Text(
        string='Rejection Reason',
        help='Reason for rejecting the evaluation',
        tracking=True
    )
    is_employee = fields.Boolean(
        string='Is Employee',
        compute='_compute_is_employee',
        store=False,
        help='Indicates if the user is an employee',
        tracking=True
    )
    is_manager = fields.Boolean(
        string='Is Manager',
        compute='_compute_is_manager',
        store=False,
        help='Indicates if the user is a manager',
        tracking=True
    )
    rejected_by = fields.Char(string="Rejected By", tracking=True)
    
    
    @api.depends('employee_id.user_id', 'state')
    def _compute_is_employee(self):
        for record in self:
            record.is_employee = record.employee_id.user_id == self.env.user
            
    @api.depends('manager_id.user_id', 'state')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = record.manager_id.user_id == self.env.user
            

    @api.depends('task_evaluations.total')
    def _compute_total_task_score(self):
        for record in self:
            record.total_task_score = sum(
                task.total for task in record.task_evaluations
            )/len(record.task_evaluations) if record.task_evaluations else 0

    @api.depends('characteristic_evaluations.score')
    def _compute_total_characteristic_score(self):
        for record in self:
            record.total_characteristic_score = sum(
                char.score
                for char in record.characteristic_evaluations)*0.3

    @api.depends('total_task_score', 'total_characteristic_score')
    def _compute_total_score(self):
        for record in self:
            record.total_score = record.total_task_score + record.total_characteristic_score
            
    def populate_tasks_from_project_tasks(self):
        """
        Populate this evaluation with task evaluations based on Odoo project.task.

        - Only runs for evaluations in 'draft' state.
        - Detects whether project.task uses user_id and/or user_ids and builds a safe domain.
        """
        created_ids = []
        Task = self.env['project.task']
        PerfTask = self.env['performance.task.evaluation']

        for evaluation in self:
            if evaluation.state != 'draft' or not evaluation.employee_id or not evaluation.employee_id.user_id:
                continue
            user = evaluation.employee_id.user_id

            # Build a safe domain depending on available fields on project.task
            parts = []
            if 'user_id' in Task._fields:
                parts.append(('user_id', '=', user.id))
            if 'user_ids' in Task._fields:
                parts.append(('user_ids', 'in', [user.id]))
            if not parts:
                # nothing to search by on this installation
                continue
            if len(parts) == 1:
                domain = parts
            else:
                # combine two parts with OR
                domain = ['|', parts[0], parts[1]]

            # limit to tasks inside evaluation date range 
            if evaluation.start_date:
                domain += [
                    ("date_deadline", ">=", evaluation.start_date),
                    ("date_deadline", "<=", evaluation.end_date),
                ]
            # Only include tasks in the Done state
            # In this installation project.task uses the '1_done' key for Done state.
            # If you prefer to include all closed tasks (done or cancelled) you can
            # use ('is_closed', '=', True) instead.
            domain.append(('state', '=', '1_done'))
            tasks = Task.search(domain)
            if not tasks:
                continue

            # avoid duplicates by project_task_id if that field exists on PerfTask
            existing_task_ids = set()
            if 'project_task_id' in PerfTask._fields:
                existing_task_ids = set(PerfTask.search([('evaluation_id', '=', evaluation.id), ('project_task_id', '!=', False)]).mapped('project_task_id') or [])

            # Prefetch existing names to avoid per-task DB queries
            existing_names = set(PerfTask.search([('evaluation_id', '=', evaluation.id)]).mapped('name') or [])

            to_create = []
            for task in tasks:
                if task.id in existing_task_ids:
                    continue
                name = (task.name or "").strip() or "Project Task"
                if name in existing_names:
                    continue
                existing_names.add(name)
                vals = {
                    'evaluation_id': evaluation.id,
                    'name': name,
                    'description': task.description or '',
                }
                if 'project_task_id' in PerfTask._fields:
                    vals['project_task_id'] = task.id
                to_create.append(vals)

            if to_create:
                created = PerfTask.with_context(skip_employee_check=True).create(to_create)
                created_ids += created.ids

        return created_ids

    @api.model
    def create(self, vals):
        evualation = super(PerformanceEvaluation, self).create(vals)
        
        # fetch characteristics from performance.evaluation.config
        department_id = evualation.department_id.id if evualation.department_id else False
        characteristics = self.env['performance.evaluation.config'].search([
            ('type', '=', 'characteristic'),
            ('performance_type_id', '=', evualation.performance_type_id.id if evualation.performance_type_id else False),
        ])
        if not characteristics:
            raise ValidationError("No characteristics defined for the evaluation.")
        # Calculate total configured weight
        total_config_weight = sum(char.weight for char in characteristics)  
        # Adjust weights to sum to 30% if necessary
        weight_factor = 30.0 / total_config_weight if total_config_weight != 0 else 1.0
        characteristic_vals = [
            {
                'evaluation_id': evualation.id,
                'config_id': char.id,
                'description': char.description,
                'weight': char.weight,
                'score': 0.0,
                'comments': False,
            } for char in characteristics
        ]
        self.env['performance.characteristic.evaluation'].create(characteristic_vals)

        evualation.populate_tasks_from_project_tasks()
        return evualation


    @api.constrains('task_evaluations', 'state')
    def _check_task_evaluations(self):
        if self.state == 'submitted' and not self.task_evaluations:
            raise ValidationError("At least one task must be submitted.")

        
    # functions to open comment wizard
    def action_open_comment_wizard(self, comment=""):
        """Open the comment wizard for the evaluation."""
        return {
            'name': "Place Your Comments",
            'type': 'ir.actions.act_window',
            'res_model': 'performance.evaluation.comment.wizard',
            'view_mode': 'form',
            'target': 'new',
            "context": {"default_comment": comment},
        }
        
    def action_open_rejection_wizard(self):
        """Open the rejection wizard for the evaluation."""
        return {
            'name': "Rejection Reason",
            'type': 'ir.actions.act_window',
            'res_model': 'performance.evaluation.rejection.wizard',
            'view_mode': 'form',
            'target': 'new',
            "context": {"default_rejection_reason": self.rejection_reason},
        }

    def action_submit(self):
        self._check_task_evaluations()
        self.state = 'submitted'

    def action_evaluate(self):
        return self.action_open_comment_wizard(self.manager_comments)

    def action_approve(self):
        return self.action_open_comment_wizard(self.ceo_comments)

    def action_employee_accept(self):
        return self.action_open_comment_wizard(self.employee_comments)
        
    def action_reject(self):
        return self.action_open_rejection_wizard()


    def action_reset(self):
        """ Reset the evaluation to draft state. """
        if self.state in ['approved', 'rejected']:
            self.state = 'draft'

class PerformanceTaskEvaluation(models.Model):
    _name = 'performance.task.evaluation'
    _description = 'Task Evaluation'

    evaluation_id = fields.Many2one(
        'performance.evaluation',
        string='Evaluation',
        required=True,
        ondelete='cascade'
    )
    project_task_id = fields.Many2one(
        'project.task',
        string='Project Task',
        ondelete='set null',
        help='Optional link to the original project task'
    )
    name = fields.Char(
        string='Task Name',
        required=True,
        help='Description of the task performed'
    )
    description = fields.Html(
        string='Task Description',
        help='Detailed description of the task'
    )

    result  = fields.Html(
        string='Result',
        help='Outcome of the task'
    )
    criterion_evaluations = fields.One2many(
        'performance.task.criterion.evaluation',
        'task_id',
        string='Criterion Evaluations'
    )
    comments = fields.Text(
        string='Comments',
        help='Manager’s overall comments on the task'
    )
    total = fields.Float(
        string="Total",
        default = 0,
        compute = "_compute_total"
    )
    state = fields.Char(
        string='State',
        default='draft',
        compute='_compute_state',
        store=True,
        help='State of the task evaluation')
    
    is_employee = fields.Boolean(
        string='Is Employee',
        compute='_compute_is_employee',
        store=False,
        help='Indicates if the user is an employee',
        default=False
    )

    is_manager = fields.Boolean(
        string='Is Manager',
        compute='_compute_is_manager',
        store=False,
        help='Indicates if the user is a manager',
        default=False
    )
    
    @api.depends('evaluation_id.employee_id.user_id', 'evaluation_id.state')
    def _compute_is_employee(self):
        for record in self:
            record.is_employee = record.evaluation_id.employee_id.user_id == self.env.user
            
    @api.depends('evaluation_id.manager_id.user_id', 'evaluation_id.state')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = record.evaluation_id.manager_id.user_id == self.env.user

    @api.depends('criterion_evaluations.score')
    def _compute_total(self):
        for record in self:
            score = 0
            for val in record.criterion_evaluations:
                if val.score:
                    score += val.score
            record.total = score
            
    
    @api.depends('evaluation_id.state')
    def _compute_state(self):
        for record in self:
            record.state = record.evaluation_id.state

    @api.model
    def create(self, vals):
        # Create the task evaluation record
        task = super(PerformanceTaskEvaluation, self).create(vals)
        
        # Get the parent evaluation to determine the department
        evaluation = task.evaluation_id
        department_id = evaluation.department_id.id if evaluation.department_id else False
        
        # Fetch task criteria from performance.evaluation.config
        criteria = self.env['performance.evaluation.config'].search([
            ('type', '=', 'task'),
            '|', ('department_id', '=', department_id), ('department_id', '=', False)
        ])
        
        # If no criteria found, skip population (or raise an error if required)
        if not criteria:
            return task  # Or raise ValidationError("No task criteria defined.")
        
        # Calculate total configured weight
        total_config_weight = sum(criterion.weight for criterion in criteria)
        
        # Adjust weights to sum to 70% if necessary
        weight_factor = 70.0 / total_config_weight if total_config_weight != 0 else 1.0
        criterion_vals = [
            {
                'task_id': task.id,
                'config_id': criterion.id,
                'weight': criterion.weight,
                'score': 0.0,
                'comments': False,
            } for criterion in criteria
        ]
        
        # Create criterion evaluations
        if task.state != 'draft':
            raise ValidationError("Task evaluations can only be created in draft state.")
        
        # allow programmatic creation when context contains skip_employee_check
        if not task.is_employee and not self._context.get('skip_employee_check'):
            raise ValidationError("Only employees can create task evaluations.")
        self.env['performance.task.criterion.evaluation'].create(criterion_vals)
        
        return task

class PerformanceTaskCriterionEvaluation(models.Model):
    _name = 'performance.task.criterion.evaluation'
    _description = 'Task Criterion Evaluation'

    task_id = fields.Many2one(
        'performance.task.evaluation',
        string='Task',
        required=True,
        ondelete='cascade'
    )
    config_id = fields.Many2one(
        'performance.evaluation.config',
        string='Criterion',
        required=True,
        domain=[('type', '=', 'task')],
        help='Task criterion from configuration'
    )
    name = fields.Char(
        string='Criterion Name',
        related='config_id.name',
        store=True
    )
    weight = fields.Float(
        string='Weight (%)',
        required=True,
        help='Weight of the criterion (%)'
    )
    score = fields.Float(
        string='Score',
        help='Score for the criterion (0-100)'
    )
    comments = fields.Text(
        string='Comments',
        help='Manager’s comments on the criterion'
    )
    state = fields.Char(
        string='State',
        default='draft',
        compute='_compute_state',
        store=True,
        help='State of the criterion evaluation'   
    )
    
    @api.depends('task_id.evaluation_id.state')
    def _compute_state(self):
        for record in self:
            record.state = record.task_id.evaluation_id.state

    @api.onchange('score')
    def _check_score(self):
        for record in self:
            if record.score < 0 or record.score > record.weight:
                raise ValidationError("Score must be between 0 and its weight.")

class PerformanceCharacteristicEvaluation(models.Model):
    _name = 'performance.characteristic.evaluation'
    _description = 'Characteristic Evaluation'

    evaluation_id = fields.Many2one(
        'performance.evaluation',
        string='Evaluation',
        required=True,
        ondelete='cascade'
    )
    config_id = fields.Many2one(
        'performance.evaluation.config',
        string='Characteristic',
        required=True,
        domain=[('type', '=', 'characteristic')],
        help='Characteristic from configuration'
    )
    name = fields.Char(
        string='Characteristic Name',
        related='config_id.name',
        store=True
    )
    description = fields.Html(
        string='Characteristic Description',
        store=True,
        help='Description of the characteristic'
    )
    weight = fields.Float(
        string='Weight (%)',
        required=True,
        help='Weight of the characteristic (%)'
    )
    score = fields.Float(
        string='Score',
        help='Score for the characteristic (0-100)'
    )
    comments = fields.Text(
        string='Comments',
        help='Manager’s comments on the characteristic'
    )
    state = fields.Char(
        string='State',
        default='draft',
        compute='_compute_state',
        store=True,
        help='State of the characteristic evaluation'
    )
    

    @api.depends('evaluation_id.state')
    def _compute_state(self):
        for record in self:
            record.state = record.evaluation_id.state

    @api.constrains('score')
    def _check_score(self):
        for record in self:
            if record.score < 0 or record.score > 100:
                raise ValidationError("Characteristic scores must be between 0 and 100.")
    
    @api.onchange('score')
    def _onchange_score(self):
        for record in self:
            if record.score < 0 or record.score > record.weight:
                raise ValidationError("Characteristic score must be between 0 and its weight.")

    @api.constrains('weight')
    def _check_weight(self):
        for record in self:
            if record.weight <= 0:
                raise ValidationError("Characteristic weight must be greater than 0.")

class PerformanceEvaluationConfig(models.Model):
    _name = 'performance.evaluation.config'
    _description = 'Evaluation Configuration'

    name = fields.Char(
        string='Name',
        required=True,
        help='Name of the criterion or characteristic (e.g., Quality, Reliability)'
    )
    type = fields.Selection(
        [
            ('task', 'Task Criterion'),
            ('characteristic', 'Characteristic')
        ],
        string='Type',
        required=True,
        help='Type of configuration (task criterion or characteristic)'
    )
    weight = fields.Float(
        string='Default Weight (%)',
        required=True,
        help='Default weight for the criterion or characteristic'
    )
    description = fields.Html(
        string='Description',
        help='Description of the criterion or characteristic'
    )
    department_id = fields.Many2one(
        'hr.department',
        string='Department',
        help='Leave empty for company-wide configuration'
    )
    performance_type_id = fields.Many2one(
        'performance.type',
        string='Performance Type',
        required=True,
        tracking=True,
        help='Type of performance evaluation'
    )


    @api.constrains('weight')
    def _check_weight(self):
        for record in self:
            if record.weight <= 0:
                raise ValidationError("Configuration weight must be greater than 0.")
            
            


class RejectionWizard(models.TransientModel):
    _name = 'performance.evaluation.rejection.wizard'
    _description = 'Rejection Wizard'
    
    rejection_reason = fields.Text(string="Rejection Reason", required=True)

    def confirm_rejection(self):
        """Confirm rejection with a reason."""
        context = dict(self._context or {})
        evaluation_id = context.get('active_id')
        if not evaluation_id:
            raise ValidationError("No Performance Evaluation found to reject.")

        evaluation = self.env['performance.evaluation'].browse(evaluation_id)
        if evaluation.state == 'evaluated':
            evaluation.write({
                'state': 'submitted',
                'rejection_reason': self.rejection_reason,
                'rejected_by': "CEO/Director",
            })
        elif evaluation.state == 'approved':
            evaluation.write({
                'state': 'rejected',
                'rejection_reason': self.rejection_reason,
                'rejected_by': "Employee",
            })
        else:
            raise ValidationError("Rejection can only be done in 'Evaluated' or 'Approved' state.")
        
        if evaluation.state == 'rejected':
            # Notify the employee about the rejection
            if evaluation.employee_id.user_id:
                message = f"Your performance evaluation has been rejected. Reason: {self.rejection_reason}"
                title = "Performance Evaluation Rejected"
                self.env['custom.notification'].sudo().create({
                    'title': title,
                    'message': message,
                    'user_id': evaluation.employee_id.user_id.id,
                    'action_model': 'performance.evaluation',
                    'action_res_id': evaluation.id,
                })

        
        
class CommentWizard(models.TransientModel):
    _name = 'performance.evaluation.comment.wizard'
    _description = 'Comment Wizard'
    
    comment = fields.Text(string="Comment")

    def confirm_comment(self):
        """Confirm comment for the evaluation."""
        print("Confirming comment for the evaluation...")
        context = dict(self._context or {})
        evaluation_id = context.get('active_id')
        if not evaluation_id:
            raise ValidationError("No Performance Evaluation found to comment on.")

        evaluation = self.env['performance.evaluation'].browse(evaluation_id)
        if evaluation.state == 'submitted':
            evaluation.write({
                'manager_comments': self.comment,
                'state': 'evaluated',
            })
        elif evaluation.state == 'evaluated':
            evaluation.write({
                'ceo_comments': self.comment,
                'state': 'approved',
            })
            # notify CEO user(s) — replace group or user search as needed
            ceo_users = self.env['res.users'].search([('groups_id', 'in', self.env.ref('user_group.group_ceo').id)])
            for u in ceo_users:
                self.env['custom.notification'].sudo().create({
                    'title': "Evaluation Approved",
                    'message': f"Evaluation for {evaluation.employee_id.name} was approved.",
                    'user_id': u.id,
                    'action_model': 'performance.evaluation',
                    'action_res_id': evaluation.id,
                })
        elif evaluation.state == 'approved':
            evaluation.write({
                'employee_comments': self.comment,
                'state': 'employee_accepted',
            })
        else:
            raise ValidationError("Comments can only be added in 'Submitted' or 'Evaluated' state.")

