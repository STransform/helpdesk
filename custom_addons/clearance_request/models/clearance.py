from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class Clearance(models.Model):
    _name = 'employee.clearance'
    _description = 'Employee Clearance Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    # -----------------------
    # Fields
    # -----------------------
    name = fields.Char(string="Clearance Request", required=True, tracking=True, default=lambda self: _('New'))
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, readonly=True, tracking=True,
                                  default=lambda self: self._get_default_employee())
    department_id = fields.Many2one('hr.department', string="Department", store=True, readonly=True)
    job_id = fields.Many2one('hr.job', string="Position", store=True, readonly=True)
    employee_reason = fields.Text(string="Reason")
    date_requested = fields.Date(string="Requested Date", default=fields.Date.today, tracking=True)

    # Approval Fields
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

    # -----------------------
    # Compute Methods
    # -----------------------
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

    # -----------------------
    # Helper Methods
    # -----------------------
    @api.model
    def _get_default_employee(self):
        employee = self.env['hr.employee'].search([('user_id', '=', self.env.user.id)], limit=1)
        if not employee:
            raise ValidationError(_("No employee record found for the current user. Please ensure your user is linked to an employee record."))
        if not employee.department_id:
            raise ValidationError(_("Employee %s is not assigned to any department.") % employee.name)
        if not employee.department_id.manager_id:
            raise ValidationError(_("The department %s does not have a manager assigned.") % employee.department_id.name)
        return employee

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('employee_id'):
                vals['employee_id'] = self._get_default_employee().id
        records = super(Clearance, self).create(vals_list)
        records._onchange_employee_id()
        return records

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            self.department_id = self.employee_id.department_id
            self.job_id = self.employee_id.job_id
        else:
            self.department_id = False
            self.job_id = False

    def _handle_approval(self, approval_field, current_state, next_state, next_group_xml_id=None):
        for record in self:
            if record[approval_field] != 'pending':
                raise ValidationError(_(f"{approval_field.replace('_', ' ').title()} has already been processed."))
            if record.state != current_state:
                raise ValidationError(_(f"Can only approve from {current_state.replace('_', ' ').title()} state."))
            record.sudo().write({
                approval_field: 'approved',
                'state': next_state
            })
            if next_group_xml_id:
                next_users = self.env['res.users'].search([('groups_id', 'in', self.env.ref(next_group_xml_id).id)])
                if next_users:
                    record.message_post(
                        partner_ids=[user.partner_id.id for user in next_users],
                        body=_("Clearance request %s from %s is awaiting your approval.") % (record.name, record.employee_id.name)
                    )
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'employee.clearance',
                'view_mode': 'form',
                'res_id': record.id,
                'views': [(self.env.ref('clearance_request.view_clearance_form').id, 'form')],
            }

    def _handle_rejection(self, approval_field):
        for record in self:
            if record[approval_field] != 'pending':
                raise ValidationError(_(f"{approval_field.replace('_', ' ').title()} has already been processed."))
            record.sudo().write({
                approval_field: 'rejected',
                'state': 'rejected'
            })
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'employee.clearance',
                'view_mode': 'form',
                'res_id': record.id,
                'views': [(self.env.ref('clearance_request.view_clearance_form').id, 'form')],
            }

    # -----------------------
    # Action Methods
    # -----------------------
    def action_submit(self):
        for record in self:
            if record.state != 'draft':
                raise ValidationError(_("The clearance request has already been submitted."))
            if not record.is_creator:
                raise ValidationError(_("Only the creator can submit this request."))
            if not record.employee_id:
                raise ValidationError(_("No employee selected for the clearance request."))
            record.sudo().write({
                'name': record.name or _('New'),
                'employee_id': record.employee_id.id,
                'department_id': record.employee_id.department_id.id,
                'job_id': record.employee_id.job_id.id if record.employee_id.job_id else False,
                'employee_reason': record.employee_reason or False,
                'state': 'in_progress',
            })
            if record.manager_id and record.manager_id.user_id:
                record.message_post(
                    partner_ids=record.manager_id.user_id.partner_id.ids,
                    body=_("Clearance request %s from %s is awaiting your approval.") % (record.name, record.employee_id.name)
                )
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
                raise ValidationError(_("Only the department manager can approve this request."))
            return record._handle_approval('manager_approval', 'in_progress', 'manager_approved', 'user_group.group_property_approval')

    def action_manager_reject(self):
        for record in self:
            if not record.is_manager:
                raise ValidationError(_("Only the department manager can reject this request."))
            return record._handle_rejection('manager_approval')

    def action_property_approve(self):
        for record in self:
            if not record.is_property_approve:
                raise ValidationError(_("Only the property team can approve this request."))
            if record.manager_approval != 'approved':
                raise ValidationError(_("Manager approval is required before property approval."))
            return record._handle_approval('property_approval', 'manager_approved', 'property_approved', 'user_group.group_finance_approval')

    def action_property_reject(self):
        for record in self:
            if not record.is_property_approve:
                raise ValidationError(_("Only the property team can reject this request."))
            return record._handle_rejection('property_approval')

    def action_finance_approve(self):
        for record in self:
            if not record.is_finance_approve:
                raise ValidationError(_("Only the finance team can approve this request."))
            if record.property_approval != 'approved':
                raise ValidationError(_("Property approval is required before finance approval."))
            return record._handle_approval('finance_approval', 'property_approved', 'finance_approved', 'user_group.group_hr_director')

    def action_finance_reject(self):
        for record in self:
            if not record.is_finance_approve:
                raise ValidationError(_("Only the finance team can reject this request."))
            return record._handle_rejection('finance_approval')

    def action_hr_approve(self):
        for record in self:
            if not record.is_hr_approve:
                raise ValidationError(_("Only the HR team can approve this request."))
            if record.finance_approval != 'approved':
                raise ValidationError(_("Finance approval is required before HR approval."))
            return record._handle_approval('hr_approval', 'finance_approved', 'hr_approved', 'user_group.group_dceo')

    def action_hr_reject(self):
        for record in self:
            if not record.is_hr_approve:
                raise ValidationError(_("Only the HR team can reject this request."))
            return record._handle_rejection('hr_approval')

    def action_dceo_approve(self):
        for record in self:
            if not record.is_dceo_approve:
                raise ValidationError(_("Only the DCEO can approve this request."))
            if record.hr_approval != 'approved':
                raise ValidationError(_("HR approval is required before DCEO approval."))
            return record._handle_approval('dceo_approval', 'hr_approved', 'dceo_approved', 'user_group.group_ceo')

    def action_dceo_reject(self):
        for record in self:
            if not record.is_dceo_approve:
                raise ValidationError(_("Only the DCEO can reject this request."))
            return record._handle_rejection('dceo_approval')

    def action_ceo_approve(self):
        for record in self:
            if not record.is_ceo_approve:
                raise ValidationError(_("Only the CEO can approve this request."))
            if record.dceo_approval != 'approved':
                raise ValidationError(_("DCEO approval is required before CEO approval."))
            record.sudo().write({
                'ceo_approval': 'approved',
                'state': 'approved'
            })
            if record.employee_id:
                record.employee_id.sudo().write({'active': False})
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
                raise ValidationError(_("Only the CEO can reject this request."))
            return record._handle_rejection('ceo_approval')