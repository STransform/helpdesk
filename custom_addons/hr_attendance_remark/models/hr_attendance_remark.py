from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
import logging

_logger = logging.getLogger(__name__)

class HrAttendanceRemark(models.Model):
    _name = 'hr.attendance.remark'
    _description = 'Attendance Remark'

    name = fields.Char(string="Remark Reference", compute='_compute_name', store=False)
    attendance_id = fields.Many2one(
        'hr.attendance', 
        string="Attendance", 
        required=True, 
        ondelete='cascade', 
        index=True,
        domain=lambda self: [
            ('employee_id.user_id', '=', self.env.user.id),  # Only current employees
            # The attendance module in this instance adds a 'status' field (not 'attendance_status'),
            # so filter by that field. This avoids referencing a non-existing field during registry setup.
            ('status', 'in', ['late_in', 'early_out', 'absent', 'late_in_and_early_out'])
        ]
    )  # Link to hr.attendance
    
    remark = fields.Text(string="Remark")
    employee_id = fields.Many2one(
        related="attendance_id.employee_id",
        string="Employee",
        store=True,
        readonly=True,
    )  # Automatically get employee_id from hr.attendance

    manager_id = fields.Many2one(string="Approver", related="employee_id.parent_id", store=True, readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], string='State', default='draft', readonly=True, copy=False, tracking=True)

    is_manager = fields.Boolean(
        string='Is Manager',
        compute='_compute_is_manager',
        store=False
    )
    is_creator = fields.Boolean(string="Is Creator", compute="_compute_is_creator", store=False)

    # Keep the field name 'attendance_status' on this model for compatibility with views,
    # but source it from the attendance 'status' field which exists in the attendance-status addon.
    attendance_status = fields.Selection(
        selection=lambda self: self.env['hr.attendance']._fields.get('status') and self.env['hr.attendance']._fields['status'].selection or [],
        string="Attendance Status",
        related="attendance_id.status",
        store=True,
        readonly=True
    )
    _sql_constraints = [
        ('attendance_id_unique', 
         'unique(attendance_id)', 
         'The selected attendance ID already has a remark.')
    ]

    @api.depends('attendance_id')
    def _compute_name(self):
        for record in self:
            if record.attendance_id:
                record.name = f"Remark for {record.attendance_id.employee_id.name} on {record.attendance_id.check_in.strftime('%Y-%m-%d')}"
            else:
                record.name = "New Remark"

    # add notification function 
    @api.model
    def send_notification(self, message, user, title, model, res_id):
        """Send a notification to a specific user.

        Args:
            message (str): The notification message
            user (res.users|int|False): The user record or user id to notify
            title (str): The notification title
            model (str): The model name
            res_id (int): The record ID
        """
        # user may be a browse record or falsy. Avoid creating notifications without a valid user_id
        if not user:
            _logger.warning('send_notification: no user provided for notification "%s" (model=%s res_id=%s)', title, model, res_id)
            return False
        # accept either record or integer id
        user_id = getattr(user, 'id', None) or (user if isinstance(user, int) else None)
        if not user_id:
            _logger.warning('send_notification: invalid user provided for notification "%s": %r', title, user)
            return False

        try:
            self.env['custom.notification'].create({
                'title': title,
                'message': message,
                'user_id': user_id,
                'action_model': model,
                'action_res_id': res_id,
            })
        except Exception as e:
            # Log but don't break the business flow
            _logger.exception('Failed to create custom.notification for user_id=%s: %s', user_id, e)
            return False
        return True


    @api.depends('create_uid')
    def _compute_is_creator(self):
        for record in self:
            # For new records, create_uid is not yet set, but the current user is the creator.
            # For existing records, check if create_uid matches the current user.
            try:
                is_new = not bool(record.id)
            except Exception:
                is_new = True
            record.is_creator = bool(is_new or (record.create_uid and record.create_uid.id == self.env.user.id))


    @api.model
    def create(self, vals):
        """Ensure that only the logged-in user's attendance can be added"""
        attendance = self.env['hr.attendance'].browse(vals.get('attendance_id'))
        if attendance.employee_id.user_id != self.env.user:
            raise ValidationError("You can only add remarks for your own attendance.")
        return super(HrAttendanceRemark, self).create(vals)

    @api.depends('manager_id')
    def _compute_is_manager(self):
        for record in self:
            # guard against missing manager or user to avoid AttributeError when view evaluates the field
            try:
                record.is_manager = bool(record.manager_id and record.manager_id.user_id and record.manager_id.user_id.id == self.env.uid)
            except Exception:
                record.is_manager = False



    # approved by manager
    def action_approve(self):
        """Approve the remark and update the corresponding attendance record"""
        for record in self:
            # prevent approving when not in submitted state
            if record.state != 'submitted':
                raise UserError('Only submitted remarks can be approved.')
            if not record.attendance_id:
                raise UserError("Attendance record not found. Unable to approve the remark.")
            # Write the remark to hr.attendance using sudo
            record.attendance_id.sudo().write({'remark': record.remark})
            record.state = 'approved'

            title = "Remark Approved"
            message = f"Your remark has been approved."
            # notify employee if they have a linked user
            employee_user = record.employee_id.user_id
            if employee_user:
                try:
                    employee_user.notify_success(title=title, message=message)
                except Exception:
                    _logger.exception('Failed to call notify_success on user %s', employee_user)
                # create custom.notification if possible
                self.send_notification(message, employee_user, title, model=self._name, res_id=self.id)

            # notify the action performer as feedback
            try:
                self.env.user.notify_success("Remark Approved!")
            except Exception:
                _logger.exception('Failed to notify current user after approval')
        # refresh the client view so modifiers/buttons get updated
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    

    # rejected by manager
    def action_refuse(self):
        """Reject the remark"""
        for record in self:
            # only allow refusing from submitted
            if record.state != 'submitted':
                raise UserError('Only submitted remarks can be refused.')
            record.state = 'rejected'

            title = "Remark Refused"
            message = f"Your Remark has been rejected."
            user = self.create_uid
            # create custom notification if creator exists
            if user:
                self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
            try:
                self.env.user.notify_success(title=title, message=message)
            except Exception:
                _logger.exception('Failed to notify current user after refusal')
        return {'type': 'ir.actions.client', 'tag': 'reload'}


    def action_submit(self):
        """Submit the remark"""
        for record in self:
            # only allow submit from draft
            if record.state != 'draft':
                raise UserError('Only draft remarks can be submitted.')
            record.state = "submitted"

            service_manager = record.manager_id.user_id
            title = "Attendance Remark Submitted"
            message = f"{record.employee_id.name} Remark Submitted for being {record.attendance_status}"
            if service_manager:
                self.send_notification(message=message, user=service_manager, title=title, model=self._name, res_id=self.id)
            else:
                _logger.warning('action_submit: no manager user for employee %s; skipping notification', record.employee_id.name)
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    # prevent duplication via the 'Duplicate' action
    def copy(self, default=None):
        """Disallow duplication of attendance remarks to avoid data inconsistencies.

        If duplication is attempted, present a clear message to the user. Administrators
        can still duplicate by temporarily modifying code if required.
        """
        raise UserError('Duplication of attendance remarks is disabled.')
        

    def unlink(self):
        for record in self:
            # Allow delete only if record is in 'draft' state and created by current user
            if record.state != 'draft':
                raise UserError(_("You can only delete remarks in 'Draft' state."))
            if record.employee_id.user_id != self.env.user:
                raise UserError(_("You can only delete your own attendance remarks."))
        return super(HrAttendanceRemark, self).unlink()


class HrAttendance(models.Model):
    """Extend hr.attendance to store an approved remark."""
    _inherit = 'hr.attendance'

    remark = fields.Text(string='Remark')



