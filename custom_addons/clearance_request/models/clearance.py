from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class Clearance(models.Model):
    _name = 'employee.clearance'
    _description = 'Employee Clearance Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    # Fields
    name = fields.Char(string="Clearance Request", required=True, tracking=True, default=_('New'))
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, readonly=True, tracking=True,
                                  default=lambda self: self._get_default_employee())
    department_id = fields.Many2one('hr.department', string="Department", store=True, readonly=True)
    job_id = fields.Many2one('hr.job', string="Position", store=True, readonly=True)
    employee_reason = fields.Text(string="Reason")
    date_requested = fields.Date(string="Requested Date", default=fields.Date.today, tracking=True)
    manager_approval = fields.Selection([('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')],
                                       string="Manager Approval", default='pending', tracking=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', compute='_compute_manager_id', store=True, readonly=True)
    property_approval = fields.Selection([('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')],
                                        string="Property Approval", default='pending', tracking=True)
    finance_approval = fields.Selection([('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')],
                                       string="Finance Approval", default='pending', tracking=True)
    hr_approval = fields.Selection([('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')],
                                  string="HR Approval", default='pending', tracking=True)
    dceo_approval = fields.Selection([('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')],
                                    string="DCEO Approval", default='pending', tracking=True)
    ceo_approval = fields.Selection([('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')],
                                   string="CEO Approval", default='pending', tracking=True)
    rejection_reason = fields.Text(string="Rejection Reason")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('in_progress', 'In Progress'),
        ('manager_approved', 'Manager Approved'),
        ('property_approved', 'Property Approved'),
        ('finance_approved', 'Finance Approved'),
        ('hr_approved', 'HR Approved'),
        ('dceo_approved', 'DCEO Approved'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], string="Status", default='draft', tracking=True)

    # Access Control Fields
    is_creator = fields.Boolean(compute='_compute_is_creator', store=False)
    is_manager = fields.Boolean(compute='_compute_is_manager', store=False)
    is_property_approve = fields.Boolean(compute="_compute_is_property_approve", store=False)
    is_finance_approve = fields.Boolean(compute="_compute_is_finance_approve", store=False)
    is_hr_approve = fields.Boolean(compute="_compute_is_hr_approve", store=False)
    is_dceo_approve = fields.Boolean(compute="_compute_is_dceo_approve", store=False)
    is_ceo_approve = fields.Boolean(compute="_compute_is_ceo_approve", store=False)

    # Compute Methods
    @api.depends('employee_id')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.employee_id.user_id == self.env.user if record.employee_id else False

    @api.depends('employee_id', 'employee_id.department_id', 'employee_id.department_id.manager_id')
    def _compute_manager_id(self):
        for record in self:
            if record.employee_id and record.employee_id.department_id:
                record.department_id = record.employee_id.department_id
                record.manager_id = record.employee_id.department_id.manager_id
            else:
                record.department_id = False
                record.manager_id = False

    @api.depends('manager_id', 'manager_id.user_id')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = record.manager_id.user_id == self.env.user if record.manager_id and record.manager_id.user_id else False

    @api.depends('employee_id')
    def _compute_is_property_approve(self):
        for record in self:
            record.is_property_approve = self.env.user.has_group("user_group.group_property_approval")

    @api.depends('employee_id')
    def _compute_is_finance_approve(self):
        for record in self:
            record.is_finance_approve = self.env.user.has_group("user_group.group_finance_approval")

    @api.depends('employee_id')
    def _compute_is_hr_approve(self):
        for record in self:
            record.is_hr_approve = self.env.user.has_group("user_group.group_hr_director")

    @api.depends('employee_id')
    def _compute_is_dceo_approve(self):
        for record in self:
            record.is_dceo_approve = self.env.user.has_group("user_group.group_dceo")

    @api.depends('employee_id')
    def _compute_is_ceo_approve(self):
        for record in self:
            record.is_ceo_approve = self.env.user.has_group("user_group.group_ceo")

    # Helper Methods
    @api.model
    def _get_default_employee(self):
        employee = self.env['hr.employee'].search([('user_id', '=', self.env.user.id)], limit=1)
        if not employee:
            raise ValidationError(_("No employee record found for the current user."))
        if not employee.department_id:
            raise ValidationError(_("Employee %s is not assigned to a department.") % employee.name)
        if not employee.department_id.manager_id:
            raise ValidationError(_("Department %s has no manager assigned.") % employee.department_id.name)
        return employee

    @api.model
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('employee_id'):
                vals['employee_id'] = self._get_default_employee().id
        records = super(Clearance, self).create(vals_list)
        for record in records:
            record._onchange_employee_id()
            record.message_post(body=_("Clearance request created by %s.") % record.employee_id.name)
            if record.manager_id and record.manager_id.user_id and record.manager_id.user_id.partner_id:
                title = "New Clearance Request Created"
                message = f"A new clearance request '{record.name}' has been created by {record.employee_id.name}."
                record.send_notification(message, record.manager_id.user_id, title, model=record._name, res_id=record.id)
        return records

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            self.department_id = self.employee_id.department_id
            self.job_id = self.employee_id.job_id
        else:
            self.department_id = False
            self.job_id = False

    def _handle_approval(self, approval_field, current_state, next_state):
        for record in self:
            if record[approval_field] != 'pending':
                raise ValidationError(_(f"{approval_field.replace('_', ' ').title()} has already been processed."))
            if record.state != current_state:
                raise ValidationError(_(f"Can only approve from {current_state.replace('_', ' ').title()} state."))
            record.write({
                approval_field: 'approved',
                'state': next_state
            })
            stage_name = approval_field.replace('_approval', '').title()
            record.message_post(body=_("Approved at %s stage by %s.") % (stage_name, self.env.user.name))
            # Notify the employee
            if record.employee_id.user_id and record.employee_id.user_id.partner_id:
                title = f"Clearance Request {stage_name} Approved"
                message = f"Clearance request '{record.name}' has been approved at the {stage_name} stage."
                record.send_notification(message, record.employee_id.user_id, title, model=record._name, res_id=record.id)
            # Notify the next approver
            next_approver = False
            if approval_field == 'manager_approval':
                property_group = self.env.ref('user_group.group_property_approval', raise_if_not_found=False)
                if not property_group:
                    raise ValidationError(_("Property Approval group not found. Please ensure the 'user_group' module is installed and configured correctly."))
                for user in property_group.users:
                    if user.partner_id:
                        title = "Clearance Request Awaiting Property Approval"
                        message = f"Clearance request '{record.name}' requires your review for property approval."
                        record.send_notification(message, user, title, model=record._name, res_id=record.id)
            elif approval_field == 'property_approval':
                finance_group = self.env.ref('user_group.group_finance_approval', raise_if_not_found=False)
                if not finance_group:
                    raise ValidationError(_("Finance Approval group not found. Please ensure the 'user_group' module is installed and configured correctly."))
                for user in finance_group.users:
                    if user.partner_id:
                        title = "Clearance Request Awaiting Finance Approval"
                        message = f"Clearance request '{record.name}' requires your review for finance approval."
                        record.send_notification(message, user, title, model=record._name, res_id=record.id)
            elif approval_field == 'finance_approval':
                hr_group = self.env.ref('user_group.group_hr_director', raise_if_not_found=False)
                if not hr_group:
                    raise ValidationError(_("HR Director group not found. Please ensure the 'user_group' module is installed and configured correctly."))
                for user in hr_group.users:
                    if user.partner_id:
                        title = "Clearance Request Awaiting HR Approval"
                        message = f"Clearance request '{record.name}' requires your review for HR approval."
                        record.send_notification(message, user, title, model=record._name, res_id=record.id)
            elif approval_field == 'hr_approval':
                dceo_group = self.env.ref('user_group.group_dceo', raise_if_not_found=False)
                if not dceo_group:
                    raise ValidationError(_("DCEO group not found. Please ensure the 'user_group' module is installed and configured correctly."))
                for user in dceo_group.users:
                    if user.partner_id:
                        title = "Clearance Request Awaiting DCEO Approval"
                        message = f"Clearance request '{record.name}' requires your review for DCEO approval."
                        record.send_notification(message, user, title, model=record._name, res_id=record.id)
            elif approval_field == 'dceo_approval':
                ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
                if not ceo_group:
                    raise ValidationError(_("CEO group not found. Please ensure the 'user_group' module is installed and configured correctly."))
                for user in ceo_group.users:
                    if user.partner_id:
                        title = "Clearance Request Awaiting CEO Approval"
                        message = f"Clearance request '{record.name}' requires your review for CEO approval."
                        record.send_notification(message, user, title, model=record._name, res_id=record.id)
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'employee.clearance',
                'view_mode': 'form',
                'res_id': record.id,
                'views': [(self.env.ref('clearance_request.view_clearance_form').id, 'form')],
            }

    # Action Methods
    def action_submit(self):
        for record in self:
            if record.state != 'draft':
                raise ValidationError(_("Request already submitted."))
            if not record.is_creator:
                raise ValidationError(_("Only the creator can submit this request."))
            if not record.employee_id:
                raise ValidationError(_("No employee selected."))
            record.write({
                'name': record.name or _('New'),
                'employee_id': record.employee_id.id,
                'department_id': record.employee_id.department_id.id,
                'job_id': record.employee_id.job_id.id if record.employee_id.job_id else False,
                'employee_reason': record.employee_reason or False,
                'state': 'in_progress',
            })
            record.message_post(body=_("Clearance request submitted by %s.") % record.employee_id.name)
            if record.manager_id and record.manager_id.user_id and record.manager_id.user_id.partner_id:
                title = "Clearance Request Awaiting Manager Approval"
                message = f"Clearance request '{record.name}' requires your review for manager approval."
                record.send_notification(message, record.manager_id.user_id, title, model=record._name, res_id=record.id)
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'employee.clearance',
            'view_mode': 'form',
            'res_id': record.id,
            'views': [(self.env.ref('clearance_request.view_clearance_form').id, 'form')],
        }

    def action_manager_approve(self):
        for record in self:
            if not record.is_manager:
                raise ValidationError(_("Only the department manager can approve."))
            return record._handle_approval('manager_approval', 'in_progress', 'manager_approved')

    def action_manager_reject(self):
        for record in self:
            if not record.is_manager:
                raise ValidationError(_("Only the department manager can reject."))
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'clearance.rejection.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_clearance_id': record.id,
                    'default_approval_field': 'manager_approval'
                }
            }

    def action_property_approve(self):
        for record in self:
            if not record.is_property_approve:
                raise ValidationError(_("Only the property team can approve."))
            if record.manager_approval != 'approved':
                raise ValidationError(_("Manager approval required first."))
            return record._handle_approval('property_approval', 'manager_approved', 'property_approved')

    def action_property_reject(self):
        for record in self:
            if not record.is_property_approve:
                raise ValidationError(_("Only the property team can reject."))
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'clearance.rejection.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_clearance_id': record.id,
                    'default_approval_field': 'property_approval'
                }
            }

    def action_finance_approve(self):
        for record in self:
            if not record.is_finance_approve:
                raise ValidationError(_("Only the finance team can approve."))
            if record.property_approval != 'approved':
                raise ValidationError(_("Property approval required first."))
            return record._handle_approval('finance_approval', 'property_approved', 'finance_approved')

    def action_finance_reject(self):
        for record in self:
            if not record.is_finance_approve:
                raise ValidationError(_("Only the finance team can reject."))
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'clearance.rejection.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_clearance_id': record.id,
                    'default_approval_field': 'finance_approval'
                }
            }

    def action_hr_approve(self):
        for record in self:
            if not record.is_hr_approve:
                raise ValidationError(_("Only the HR team can approve."))
            if record.finance_approval != 'approved':
                raise ValidationError(_("Finance approval required first."))
            return record._handle_approval('hr_approval', 'finance_approved', 'hr_approved')

    def action_hr_reject(self):
        for record in self:
            if not record.is_hr_approve:
                raise ValidationError(_("Only the HR team can reject."))
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'clearance.rejection.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_clearance_id': record.id,
                    'default_approval_field': 'hr_approval'
                }
            }

    def action_dceo_approve(self):
        for record in self:
            if not record.is_dceo_approve:
                raise ValidationError(_("Only the DCEO can approve."))
            if record.hr_approval != 'approved':
                raise ValidationError(_("HR approval required first."))
            return record._handle_approval('dceo_approval', 'hr_approved', 'dceo_approved')

    def action_dceo_reject(self):
        for record in self:
            if not record.is_dceo_approve:
                raise ValidationError(_("Only the DCEO can reject."))
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'clearance.rejection.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_clearance_id': record.id,
                    'default_approval_field': 'dceo_approval'
                }
            }

    def action_ceo_approve(self):
        for record in self:
            if not record.is_ceo_approve:
                raise ValidationError(_("Only the CEO can approve."))
            if record.dceo_approval != 'approved':
                raise ValidationError(_("DCEO approval required first."))
            record.write({
                'ceo_approval': 'approved',
                'state': 'approved'
            })
            record.message_post(body=_("Approved at CEO stage by %s.") % self.env.user.name)
            if record.employee_id:
                record.employee_id.write({'active': False})
            if record.employee_id.user_id and record.employee_id.user_id.partner_id:
                title = "Clearance Request Approved"
                message = f"Clearance request '{record.name}' has been approved by the CEO."
                record.send_notification(message, record.employee_id.user_id, title, model=record._name, res_id=record.id)
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'employee.clearance',
                'view_mode': 'form',
                'res_id': record.id,
                'views': [(self.env.ref('clearance_request.view_clearance_form').id, 'form')],
            }

    def action_ceo_reject(self):
        for record in self:
            if not record.is_ceo_approve:
                raise ValidationError(_("Only the CEO can reject."))
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'clearance.rejection.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'default_clearance_id': record.id,
                    'default_approval_field': 'ceo_approval'
                }
            }

class ClearanceRejectionWizard(models.TransientModel):
    _name = 'clearance.rejection.wizard'
    _description = 'Clearance Rejection Reason'

    clearance_id = fields.Many2one('employee.clearance', string='Clearance Request', required=True)
    approval_field = fields.Char(string='Approval Field', required=True)
    rejection_reason = fields.Text(string='Rejection Reason', required=True)

    def action_confirm_rejection(self):
        self.ensure_one()
        clearance = self.clearance_id
        approval_field = self.approval_field
        if clearance[approval_field] != 'pending':
            raise ValidationError(_(f"{approval_field.replace('_', ' ').title()} has already been processed."))
        clearance.write({
            approval_field: 'rejected',
            'state': 'rejected',
            'rejection_reason': self.rejection_reason
        })
        stage_name = approval_field.replace('_approval', '').title()
        clearance.message_post(body=_("Rejected at %s stage by %s with reason: %s") % (
            stage_name, self.env.user.name, self.rejection_reason))
        if clearance.employee_id.user_id and clearance.employee_id.user_id.partner_id:
            title = f"Clearance Request Rejected at {stage_name} Stage"
            message = f"Clearance request '{clearance.name}' has been rejected at the {stage_name} stage with reason: {self.rejection_reason or 'No reason provided'}."
            clearance.send_notification(message, clearance.employee_id.user_id, title, model=clearance._name, res_id=clearance.id)
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'employee.clearance',
            'view_mode': 'form',
            'res_id': clearance.id,
            'views': [(self.env.ref('clearance_request.view_clearance_form').id, 'form')],
        }