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
    response_id = fields.Many2one(
        "survey.user_input", "Survey Response", ondelete="set null"
    )

    score = fields.Float("Survey Score", readonly=True, tracking=True)
    employee_comment = fields.Text("Employee Comment or Sign on")

    evaluation_status = fields.Selection(
        [
            ("draft", "Draft"),
            ("in_progress", "In Progress"),
            ("manager_review", "Manager Review"),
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
        string="Answers",
    )
    year = fields.Char("Year", compute="_compute_year", store=True)
    total_score = fields.Float("Total Score", readonly=True, tracking=True)
    all_answers = fields.Text("Recorded Answers", readonly=True)

    is_employee = fields.Boolean(compute="_compute_is_employee")
    is_manager = fields.Boolean(compute="_compute_is_manager")
    is_manager_of_manager = fields.Boolean(compute="_compute_is_manager_of_manager")
    is_manager_to_employee = fields.Boolean(compute="_compute_is_manager_to_employee")
    is_manager_start = fields.Boolean(compute="_compute_is_manager_start")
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
                record.employee_id.parent_id.parent_id.user_id.id == self.env.uid
                and record.evaluation_status == "manager_review"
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

    @api.depends("employee_id")
    def _compute_manager_id(self):
        """Automatically assign the manager based on the employee's parent_id."""
        for record in self:
            record.manager_id = (
                record.employee_id.parent_id if record.employee_id else None
            )
            
    # notification function
    @api.model
    def send_notification(self, message, user, title, model, res_id,action_id=None):
        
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
            # Allow starting/resuming if status is draft or in_progress with incomplete survey
            if record.evaluation_status not in ("draft", "in_progress"):
                raise ValidationError(
                    _("The evaluation is already completed or in an invalid state.")
                )
            if (
                record.evaluation_status == "in_progress"
                and record.response_id
                and record.response_id.state == "done"
            ):
                 # Return action to reload the form window
                return {
                    "type": "ir.actions.act_window",
                    "res_model": self._name,
                    "res_id": record.id,
                    "view_mode": "form",
                    "views": [(self.env.ref("hr_performance.view_performance_evaluation_form").id, "form")],
                    "target": "current",
                    "warning": {
                        "title": _("Survey Already Completed"),
                        "message": _("The survey is already completed. Please submit it to the employee.")
                    }
                }
                

            if not record.manager_id:
                raise ValidationError(
                    _("The employee does not have a manager assigned.")
                )
            if (
                not record.manager_id.user_id
                or not record.manager_id.user_id.partner_id
            ):
                raise ValidationError(
                    _(
                        "The manager does not have a linked user/partner to start the survey."
                    )
                )
            if (
                record.schedule_id.state == "closed"
                or record.schedule_id.scheduled_date < fields.Date.today()
            ):
                raise ValidationError(
                    _(
                        "The form is either closed or expired! Please contact the HR Director."
                    )
                )

            # Use existing response if in_progress, otherwise create a new one
            if record.evaluation_status == "in_progress" and record.response_id:
                response = record.response_id
            else:
                # Create and link the survey response
                response = record.survey_id._create_answer(
                    survey_id=record.survey_id.id,
                    partner_id=record.manager_id.user_id.partner_id.id,
                )
                if not response:
                    raise ValidationError(
                        _(
                            "Failed to create a survey response. Please check the survey configuration."
                        )
                    )
                record.response_id = response.id
                record.evaluation_status = "in_progress"

            survey_url = response.get_start_url()
            return {
                "type": "ir.actions.act_url",
                "url": survey_url,
                "target": "new",
            }
    def action_submit_to_employee(self):
        """Submit the evaluation for employee review."""
        for record in self:
            if record.evaluation_status != "in_progress":
                raise ValidationError(
                    _("You can only submit evaluations that are in progress.")
                )

            if not record.response_id or record.response_id.state != "done":
                raise ValidationError(
                    _("The survey must be completed before submission.")
                )

            # Fetch the answers from the survey
            answers = self.env["survey.user_input.line"].search(
                [("user_input_id", "=", record.response_id.id)]
            )

            if not answers:
                raise ValidationError(_("No answers found for this survey response."))

            # Clear existing answers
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
                    }
                )

                # Add the score to the total score
                temp = answer_text
                if not answer_text == "Skipped":
                    temp = eval((answer_text))
                else:
                    temp = 0
                total_score += temp
                length += 1

            # Store the total score in the evaluation record
            # curr = 0
            # if length > 0:
            #     curr = length * 5
            #     total_score = total_score * 100 / curr

            record.total_score = total_score

            # conditionally set the state employee_review and manager_review and send notification
            emp_manager_of_manager = record.employee_id.parent_id.parent_id
            if not emp_manager_of_manager:
            # send notification to employee
                if record.employee_id.user_id:
                    action_id = self.env.ref(
                        "hr_performance.action_performance_evaluation"
                    ).id
                    

                    self.send_notification(
                        message="Your evaluation is completed Please Accept it!",
                        user=record.employee_id.user_id,
                        title="Evaluation Completed",
                        model=self._name,
                        res_id=self.id,
                        action_id=action_id,
                    )
                    record.evaluation_status = "employee_review"
            else:
                # send notification to employee manager
                if emp_manager_of_manager.user_id:
                    action_id = self.env.ref(
                        "hr_performance.action_performance_evaluation"
                    ).id

                    self.send_notification(
                        message="An employee evaluation requires your review. Please review and approve or reject the evaluation.",
                        user=emp_manager_of_manager.user_id,
                        title="Evaluation Requires Review",
                        model=self._name,
                        res_id=self.id,
                        action_id=action_id,
                    )
                    record.evaluation_status = "manager_review"
                    
    def action_manager_review(self):
        """Approve the evaluation by the manager."""
        for record in self:
            if record.evaluation_status != "manager_review":
                raise ValidationError(_("You can only approve evaluations under review."))
            
            record.evaluation_status = "employee_review"
            # send notification to employee
            if record.employee_id.user_id:
                action_id = self.env.ref(
                        "hr_performance.action_performance_evaluation"
                    ).id
                self.send_notification(
                    message="Evaluation Approved by Manager",
                    user=record.employee_id.user_id,
                    title="Evaluation Approved",
                    model=self._name,
                    res_id=self.id,
                    action_id=action_id,
                )

    def action_reject(self):
        """Reject the batch."""
        return {
            "name": "Reject Overtime Request",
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
                self.action_mark_completed()
                if user:
                    self.send_notification(
                        message="Evaluation Accepted by Employee Submitted ",
                        user=user,
                        title="Evaluation Submitted",
                        model=self._name,
                        res_id=self.id,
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
            # send notification to hr 
            hr_group = self.env.ref("user_group.group_hr_office")
            for user in hr_group.users:
                action_id = self.env.ref(
                        "hr_performance.action_performance_evaluation"
                    ).id

                if user:
                    action_id = self.env.ref(
                        "hr_performance.action_performance_evaluation"
                    ).id
                    self.send_notification(
                        message="Evaluation Accepted by Employee Submitted ",
                        user=user,
                        title="Evaluation Submitted",
                        model=self._name,
                        res_id=self.id,
                        action_id=action_id,
                    )

    def action_mark_completed(self):
        """Mark the evaluation as completed, store questions and answers, and calculate the total score."""
        for record in self:
            # Validation: Ensure the survey is completed
            if not record.response_id or record.response_id.state != "done":
                raise ValidationError(
                    _(
                        "The survey has not been completed. Complete the survey before marking this evaluation as completed."
                    )
                )

            # Update evaluation status
            record.evaluation_status = "completed"

            # Log the result for the employee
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