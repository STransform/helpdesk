from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import datetime


class HrPerformanceEvaluation(models.Model):
    _name = "hr.performance.evaluation"
    _description = "Performance Evaluation"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "employee_id"
    _order = "create_date desc"
    
     
    schedule_id = fields.Many2one(
        "hr.evaluation.schedule", "Evaluation Schedule", ondelete="cascade"
    )
    employee_id = fields.Many2one(
        "hr.employee", "Employee", required=True, tracking=True
    )
    manager_id = fields.Many2one(
        "hr.employee",
        "Manager",
        compute="_compute_manager_id",
        store=True,
        readonly=True,
    )
    department_id = fields.Many2one(
        "hr.department", "Department", related="employee_id.department_id", readonly=True
    )
    survey_id = fields.Many2one(
        "survey.survey", "Survey Template", required=True, tracking=True
    )
    director_survey_id = fields.Many2one(
        "survey.survey", "Director Survey Template", required=True, tracking=True
    )
    response_id = fields.Many2one(
        "survey.user_input", "Manager Survey Response", ondelete="set null"
    )
    director_response_id = fields.Many2one(
        "survey.user_input", "Director Survey Response", ondelete="set null"
    )

    score = fields.Float("Survey Score", readonly=True, tracking=True)
    employee_comment = fields.Text("Employee Comment or Sign on")

    evaluation_status = fields.Selection(
        [
            ("draft", "Draft"),
            ("in_progress", "In Progress"),
            ("manager_review", "Manager Review"),
            ("director_review", "Director Review"),  # Added for director evaluation
            ("employee_review", "Employee Review"),
            ("employee_rejected", "Employee Rejected"),
            ("employee_accepted", "Employee Accepted"),
            ("completed", "Completed"),
        ],
        default="draft",
        string="Status",
        tracking=True,
    )

    answer_ids = fields.One2many(
        "hr.performance.evaluation.answer",
        "performance_evaluation_id",
        string="Manager Answers",
        domain=[('is_director_answer', '=', False)],
    )
    director_answer_ids = fields.One2many(
        "hr.performance.evaluation.answer",
        "performance_evaluation_id",
        string="Director Answers",
        domain=[('is_director_answer', '=', True)],
    )
    manager_total_score = fields.Float("Manager Total Score", store=True, readonly=True)
    director_total_score = fields.Float("Director Total Score", store=True, readonly=True)
    year = fields.Char("Year", compute="_compute_year", store=True)
    total_score = fields.Float("Total Score", readonly=True, tracking=True)
    all_answers = fields.Text("Recorded Answers", readonly=True)

    is_employee = fields.Boolean(compute="_compute_is_employee")
    is_manager = fields.Boolean(compute="_compute_is_manager")
    is_manager_of_manager = fields.Boolean(compute="_compute_is_manager_of_manager")
    is_director = fields.Boolean(compute="_compute_is_director")
    is_manager_to_employee = fields.Boolean(compute="_compute_is_manager_to_employee")
    is_director_to_employee = fields.Boolean(compute="_compute_is_director_to_employee")
    is_manager_start = fields.Boolean(compute="_compute_is_manager_start")
    is_director_start = fields.Boolean(compute="_compute_is_director_start")
    rejection_reason = fields.Text("Rejection Reason", readonly=True)

    score_category = fields.Selection(
        [
            ("below_75", "Below 75"),
            ("75_to_84", "75 - 84"),
            ("85_to_94", "85 - 94"),
            ("95_above", "95 and Above"),
        ],
        string="Score Category",
        compute="_compute_score_category",
        store=True,
    )

    @api.depends("schedule_id")
    def _compute_year(self):
        for record in self:
            record.year = record.schedule_id.year if record.schedule_id else None

    @api.depends("total_score")
    def _compute_score_category(self):
        for record in self:
            if record.total_score >= 95:
                record.score_category = "95_above"
            elif record.total_score >= 85:
                record.score_category = "85_to_94"
            elif record.total_score >= 75:
                record.score_category = "75_to_84"
            else:
                record.score_category = "below_75"

    @api.depends("employee_id", "employee_id.user_id")
    def _compute_is_employee(self):
        for record in self:
            record.is_employee = record.employee_id.user_id.id == self.env.uid

    def _compute_is_manager(self):
        for record in self:
            record.is_manager = (
                record.employee_id.parent_id.user_id.id == self.env.uid
                and record.evaluation_status == "employee_accepted"
            )

    def _compute_is_manager_of_manager(self):
        for record in self:
            record.is_manager_of_manager = (
                record.employee_id.parent_id.parent_id
                and record.employee_id.parent_id.parent_id.user_id.id == self.env.uid
                and record.evaluation_status == "manager_review"
            )

    def _compute_is_director(self):
        for record in self:
            record.is_director = (
                record.employee_id.parent_id.parent_id
                and record.employee_id.parent_id.parent_id.user_id.id == self.env.uid
                and record.evaluation_status == "director_review"
            )

    @api.depends("employee_id", "evaluation_status", "response_id", "response_id.state")
    def _compute_is_manager_to_employee(self):
        for record in self:
            record.is_manager_to_employee = (
                record.employee_id.parent_id.user_id.id == self.env.uid
                and record.evaluation_status == "in_progress"
                and record.response_id
                and record.response_id.state == "done"
            )

    @api.depends("employee_id", "evaluation_status", "director_response_id", "director_response_id.state")
    def _compute_is_director_to_employee(self):
        for record in self:
            # print("Computing is_director_to_employee for record:", record.id, record.director_response_id, record.director_response_id.state, record.evaluation_status)
            record.is_director_to_employee = (
                record.employee_id.parent_id.parent_id.user_id.id == self.env.uid
                and record.evaluation_status == "director_review"
                and record.director_response_id
                and record.director_response_id.state == "done"
            )
            if record.evaluation_status not in ["draft", "in_progress", "employee_accepted", "employee_rejected", "completed","employee_review"]:
                if record.employee_id.parent_id.parent_id.user_id.id == self.env.uid:
                    record.is_director_start = not record.is_director_to_employee 
           

    @api.depends("employee_id", "evaluation_status", "response_id", "response_id.state")
    def _compute_is_manager_start(self):
        for record in self:
            record.is_manager_start = (
                record.employee_id.parent_id.user_id.id == self.env.uid
                and (
                    record.evaluation_status == "draft"
                    or (
                        record.evaluation_status == "in_progress"
                        and record.response_id
                        and record.response_id.state != "done"
                    )
                )
            )
    @api.depends("employee_id", "evaluation_status", "director_response_id", "director_response_id.state")
    def _compute_is_director_start(self):
        for record in self:
            print("Computing is_director_start for record:", record.employee_id.parent_id.parent_id.user_id.id == self.env.uid,  record.id, record.director_response_id, record.director_response_id.state, record.evaluation_status)
            record.is_director_start = (
                record.employee_id.parent_id.parent_id.user_id.id == self.env.uid
                and (
                    record.evaluation_status == "director_review"
                    or (
                        record.evaluation_status == "director_review"
                        and record.director_response_id
                        and record.director_response_id.state != "done"
                    )
                )
            )

    @api.depends("employee_id")
    def _compute_manager_id(self):
        """Automatically assign the manager based on the employee's parent_id."""
        for record in self:
            record.manager_id = (
                record.employee_id.parent_id if record.employee_id else None
            )

    # notification function
    @api.model
    def send_notification(self, message, user, title, model, res_id, action_id=None):
        vals = {
            "title": title,
            "message": message,
            "user_id": user.id,
            "action_model": model,
            "action_res_id": res_id,
        }
        if action_id:
            vals["action_id"] = action_id
        self.env["custom.notification"].create(vals)

    def action_start_evaluation(self):
        """Start or resume the survey for the manager using the survey URL in a new tab."""
        for record in self:
            if record.evaluation_status not in ("draft", "in_progress"):
                raise ValidationError(
                    _("The evaluation is already completed or in an invalid state.")
                )
            if (
                record.evaluation_status == "in_progress"
                and record.response_id
                and record.response_id.state == "done"
            ):
                return {
                    "type": "ir.actions.act_window",
                    "res_model": self._name,
                    "res_id": record.id,
                    "view_mode": "form",
                    "views": [(self.env.ref("hr_performance.view_performance_evaluation_form").id, "form")],
                    "target": "current",
                    "warning": {
                        "title": _("Survey Already Completed"),
                        "message": _("The survey is already completed. Please submit it to the director.")
                    }
                }
            if not record.manager_id:
                raise ValidationError(
                    _(f"No manager assigned to employee {record.employee_id.name}. Please assign a manager in the employee record.")
                )
            if (
                not record.manager_id.user_id
                or not record.manager_id.user_id.partner_id
            ):
                raise ValidationError(
                    _("The manager does not have a linked user/partner to start the survey.")
                )
            if (
                record.schedule_id.state == "closed"
                or record.schedule_id.scheduled_date < fields.Date.today()
            ):
                raise ValidationError(
                    _("The form is either closed or expired! Please contact the HR Director.")
                )

            # Use existing response if in_progress, otherwise create a new one
            if record.evaluation_status == "in_progress" and record.response_id:
                response = record.response_id
            else:
                response = record.survey_id._create_answer(
                    survey_id=record.survey_id.id,
                    partner_id=record.manager_id.user_id.partner_id.id,
                )
                if not response:
                    raise ValidationError(
                        _("Failed to create a survey response. Please check the survey configuration.")
                    )
                record.response_id = response.id
                record.evaluation_status = "in_progress"

            survey_url = response.get_start_url()
            return {
                "type": "ir.actions.act_url",
                "url": survey_url,
                "target": "new",
            }

    def action_start_director_evaluation(self):
        """Start or resume the survey for the director."""
        for record in self:
            # print("action_start_director_evaluation called for record:", record.id, record.evaluation_status, record.director_response_id, record.director_response_id.state, record.director_survey_id)
            if record.evaluation_status != "director_review":
                raise ValidationError(
                    _("The evaluation is not in the director review state.")
                )
            if not record.employee_id.parent_id.parent_id:
                raise ValidationError(
                    _(f"No director assigned to employee {record.employee_id.name}.")
                )
            if (
                not record.employee_id.parent_id.parent_id.user_id
                or not record.employee_id.parent_id.parent_id.user_id.partner_id
            ):
                raise ValidationError(
                    _("The director does not have a linked user/partner to start the survey.")
                )
            if (
                record.evaluation_status == "director_review"
                and record.director_response_id
                and record.director_response_id.state == "done"
            ):
                return {
                    "type": "ir.actions.act_window",
                    "res_model": self._name,
                    "res_id": record.id,
                    "view_mode": "form",
                    "views": [(self.env.ref("hr_performance.view_performance_evaluation_form").id, "form")],
                    "target": "current",
                    "warning": {
                        "title": _("Survey Already Completed"),
                        "message": _("The survey is already completed. Please submit it to the Employee.")
                    }
                }
            if not record.director_survey_id:
                raise ValidationError(
                    _("No director survey template assigned.")
                )

            # Use existing response if available, otherwise create a new one
            if record.director_response_id and record.director_response_id.state != "done":
                response = record.director_response_id
            else:
                response = record.director_survey_id._create_answer(
                    survey_id=record.director_survey_id.id,
                    partner_id=record.employee_id.parent_id.parent_id.user_id.partner_id.id,
                )
                if not response:
                    raise ValidationError(
                        _("Failed to create a director survey response.")
                    )
                record.director_response_id = response.id

            survey_url = response.get_start_url()
            return {
                "type": "ir.actions.act_url",
                "url": survey_url,
                "target": "new",
            }

    def action_director_submit(self):
        """Submit the director's evaluation for employee review."""
        for record in self:
            if record.evaluation_status != "director_review":
                raise ValidationError(
                    _("You can only submit evaluations in director review state.")
                )
            if not record.director_response_id or record.director_response_id.state != "done":
                raise ValidationError(
                    _("The director survey must be completed before submission.")
                )

            # Fetch and store director answers
            answers = self.env["survey.user_input.line"].search(
                [("user_input_id", "=", record.director_response_id.id)]
            )
            if not answers:
                raise ValidationError(_("No answers found for the director survey response."))

            record.director_answer_ids.unlink()
            director_score = 0
            director_count = 0
            for answer in answers:
                question_text = (
                    answer.question_id.display_name or answer.question_id.name
                )
                answer_text = answer.display_name or _("Skipped")
                score = answer.answer_score or 0
                self.env["hr.performance.evaluation.answer"].create(
                    {
                        "performance_evaluation_id": record.id,
                        "question": question_text,
                        "answer": answer_text,
                        "score": score,
                        "is_director_answer": True,
                    }
                )
                try:
                    score_value = float(answer_text) if answer_text != "Skipped" else 0
                except ValueError:
                    score_value = 0
                director_score += score_value
                director_count += 1

            # Calculate total score: 30% manager + 70% director
            manager_score = sum(
                float(a.answer) if a.answer != "Skipped" else 0 for a in record.answer_ids
            )
            manager_count = len(record.answer_ids)
            total_score = (
                (manager_score / manager_count * 30 / 100 if manager_count > 0 else 0) +
                (director_score / director_count * 70 / 100 if director_count > 0 else 0)
            )
            record.director_total_score = director_score
            record.total_score = total_score

            # Submit to employee
            record.evaluation_status = "employee_review"
            if record.employee_id.user_id:
                action_id = self.env.ref(
                    "hr_performance.action_performance_evaluation"
                ).id
                record.send_notification(
                    message="Your evaluation is completed. Please review and accept or reject it.",
                    user=record.employee_id.user_id,
                    title="Evaluation Completed",
                    model=self._name,
                    res_id=record.id,
                    action_id=action_id,
                )

    def action_submit_to_employee(self):
        """Submit the evaluation for director or employee review."""
        for record in self:
            if record.evaluation_status != "in_progress":
                raise ValidationError(
                    _("You can only submit evaluations that are in progress.")
                )
            if not record.response_id or record.response_id.state != "done":
                raise ValidationError(
                    _("The survey must be completed before submission.")
                )

            # Fetch the answers from the manager survey
            answers = self.env["survey.user_input.line"].search(
                [("user_input_id", "=", record.response_id.id)]
            )
            if not answers:
                raise ValidationError(_("No answers found for this survey response."))

            # Clear existing manager answers
            record.answer_ids.unlink()

            # Initialize variables to store results
            total_score = 0
            length = 0

            # Process each answer line
            for answer in answers:
                question_text = (
                    answer.question_id.display_name or answer.question_id.name
                )
                answer_text = answer.display_name or _("Skipped")
                score = answer.answer_score or 0

                # Create an answer record
                self.env["hr.performance.evaluation.answer"].create(
                    {
                        "performance_evaluation_id": record.id,
                        "question": question_text,
                        "answer": answer_text,
                        "score": score,
                        "is_director_answer": False,
                    }
                )

                # Add the score to the total score
                try:
                    score_value = float(answer_text) if answer_text != "Skipped" else 0
                except ValueError:
                    score_value = 0
                total_score += score_value
                length += 1

            # Store the manager score temporarily
            record.manager_total_score = total_score
            record.total_score = total_score / length if length > 0 else 0

            # Check for director (manager of manager)
            emp_manager_of_manager = record.employee_id.parent_id.parent_id
            if emp_manager_of_manager and emp_manager_of_manager.user_id:
                action_id = self.env.ref(
                    "hr_performance.action_performance_evaluation"
                ).id
                record.send_notification(
                    message=f"An employee evaluation for {record.employee_id.name} requires your evaluation.",
                    user=emp_manager_of_manager.user_id,
                    title="Evaluation Requires Director Evaluation",
                    model=self._name,
                    res_id=record.id,
                    action_id=action_id,
                )
                record.evaluation_status = "director_review"
            else:
                # If no director, go directly to employee review
                record.evaluation_status = "employee_review"
                if record.employee_id.user_id:
                    action_id = self.env.ref(
                        "hr_performance.action_performance_evaluation"
                    ).id
                    record.send_notification(
                        message="Your evaluation is completed. Please review and accept or reject it.",
                        user=record.employee_id.user_id,
                        title="Evaluation Completed",
                        model=self._name,
                        res_id=record.id,
                        action_id=action_id,
                    )

    def action_manager_review(self):
        """Approve the evaluation by the manager."""
        for record in self:
            if record.evaluation_status != "manager_review":
                raise ValidationError(_("You can only approve evaluations under review."))
            
            record.evaluation_status = "employee_review"
            if record.employee_id.user_id:
                action_id = self.env.ref(
                    "hr_performance.action_performance_evaluation"
                ).id
                record.send_notification(
                    message="Evaluation Approved by Manager",
                    user=record.employee_id.user_id,
                    title="Evaluation Approved",
                    model=self._name,
                    res_id=record.id,
                    action_id=action_id,
                )

    def action_reject(self):
        """Reject the evaluation."""
        return {
            "name": "Reject Evaluation",
            "type": "ir.actions.act_window",
            "res_model": "hr.performance.evaluation.rejection.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_rejection_reason": self.rejection_reason},
        }

    def action_employee_accept(self):
        for record in self:
            if record.evaluation_status != "employee_review":
                raise ValidationError(_("You can only accept after review"))
            
            record.evaluation_status = "employee_accepted"
            hr_group = self.env.ref("user_group.group_hr_office")
            for user in hr_group.users:
                action_id = self.env.ref(
                    "hr_performance.action_performance_evaluation"
                ).id
                record.action_mark_completed()
                if user:
                    record.send_notification(
                        message=f"Evaluation for {record.employee_id.name} accepted by employee.",
                        user=user,
                        title="Evaluation Submitted",
                        model=self._name,
                        res_id=record.id,
                        action_id=action_id,
                    )

    def action_submit_to_hr(self):
        """Submit the evaluation to HR."""
        for record in self:
            if record.evaluation_status != "employee_accepted":
                raise ValidationError(
                    _("You can only submit evaluations after employee review.")
                )

            record.evaluation_status = "submitted_to_hr"
            hr_group = self.env.ref("user_group.group_hr_office")
            for user in hr_group.users:
                action_id = self.env.ref(
                    "hr_performance.action_performance_evaluation"
                ).id
                if user:
                    record.send_notification(
                        message=f"Evaluation for {record.employee_id.name} accepted by employee.",
                        user=user,
                        title="Evaluation Submitted",
                        model=self._name,
                        res_id=record.id,
                        action_id=action_id,
                    )

    def action_mark_completed(self):
        """Mark the evaluation as completed, store questions and answers, and calculate the total score."""
        for record in self:
            if not record.response_id or record.response_id.state != "done":
                raise ValidationError(
                    _("The manager survey has not been completed. Complete the survey before marking this evaluation as completed.")
                )
            if record.director_survey_id and (not record.director_response_id or record.director_response_id.state != "done"):
                raise ValidationError(
                    _("The director survey has not been completed. Complete the survey before marking this evaluation as completed.")
                )

            record.evaluation_status = "completed"
            record.message_post(
                body=_("Survey completed with a total score of %.2f for %s.")
                % (record.total_score, record.employee_id.name),
                subtype_id=self.env.ref("mail.mt_note").id,
            )
class HrPerformanceEvaluationRejectionWizard(models.TransientModel):
    _name = "hr.performance.evaluation.rejection.wizard"
    _description = "Performance Evaluation Rejection Wizard"

    rejection_reason = fields.Text(string="Rejection Reason", required=True)

    def confirm_rejection(self):
        """Confirm rejection with a reason."""
        context = dict(self._context or {})
        evaluation_id = context.get('active_id')
        if not evaluation_id:
            raise ValidationError("No Performance Evaluation found to reject.")

        evaluation = self.env['hr.performance.evaluation'].browse(evaluation_id)
        if evaluation.evaluation_status != 'employee_review':
            raise ValidationError("Only evaluations under review can be rejected.")

        evaluation.write({
            'evaluation_status': 'draft',
            'rejection_reason': self.rejection_reason,
        })

        # Notify the manager to re-evaluate the employee
        if evaluation.manager_id and evaluation.manager_id.user_id:
            action_id = self.env.ref(
            "hr_performance.action_performance_evaluation"
            ).id
            evaluation.send_notification(
            message="An employee performance evaluation has been rejected and requires your re-evaluation.",
            user=evaluation.manager_id.user_id,
            title="Performance Evaluation Requires Re-evaluation",
            model=self._name,
            res_id=evaluation.id,
            action_id=action_id,
            )
        self.env.user.notify_danger("Evaluation Successfully Rejected")