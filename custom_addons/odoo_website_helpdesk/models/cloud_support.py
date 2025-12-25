from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime
import pytz

class TicketHelpdeskCloud(models.Model):
    """
    Cloud Services Support Ticket Model
    Inherits from ticket.helpdesk logic but stores in a separate table.
    """
    _name = 'ticket.helpdesk.cloud'
    _description = 'Cloud Services Support Ticket'
    _inherit = ['ticket.helpdesk']

    # --- Cloud Specific Fields ---
    issue_type = fields.Selection([
        ('technical', 'Technical Issue'),
        ('financial', 'Financial Issue'),
        ('management', 'Management Issue')
    ], string='Issue Type', help='Type of issue to determine routing.', tracking=True, required=True)

    cloud_service_type = fields.Selection([
        ('hosting', 'Hosting'),
        ('storage', 'Storage'),
        ('security', 'Security'),
        ('other', 'Other')
    ], string='Cloud Service Type', default='other', help='Type of cloud service related to the issue.')

    # Visibility field for Issue Resolved toggle in Kanban/Form
    issue_fixed_cloud_visible = fields.Boolean(
        string="Issue Fixed Visible (Cloud)",
        compute='_compute_issue_fixed_cloud_visible',
        store=False
    )

    # Override quantity (not required)
    quantity = fields.Integer(string='Quantity', required=False, default=1)

    @api.model
    def create(self, vals):
        # Set Draft stage
        if 'stage_id' not in vals:
            draft_stage = self.env.ref('odoo_website_helpdesk.stage_draft', raise_if_not_found=False)
            if draft_stage:
                vals['stage_id'] = draft_stage.id

        # Generate sequence
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('ticket.helpdesk.cloud') or _('New')

        ticket = super(TicketHelpdeskCloud, self).create(vals)

        # Auto-assign based on issue_type
        issue_type = vals.get('issue_type')
        if issue_type == 'technical':
            engineer = self.env['res.users'].search([
                ('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer').id)
            ], limit=1)
            if engineer:
                ticket.assigned_user_id = engineer.id
        elif issue_type == 'financial':
            finance = self.env['res.users'].search([
                ('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_cloud_finance').id)
            ], limit=1)
            if finance:
                ticket.assigned_user_id = finance.id
        elif issue_type == 'management':
            # Find any cloud engineer and get their department manager
            engineer = self.env['res.users'].search([
                ('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer').id)
            ], limit=1)
            if engineer and engineer.employee_id and engineer.employee_id.parent_id and engineer.employee_id.parent_id.user_id:
                ticket.assigned_user_id = engineer.employee_id.parent_id.user_id.id

        return ticket

    def action_classify_issue(self):
        self.ensure_one()
        if not self.issue_type:
            raise ValidationError(_("Please select an Issue Type before proceeding."))

        if self.issue_type == 'financial':
            self._submit_to_finance_officer()
        # technical/management: no extra action needed

    @api.depends('stage_id.name', 'assigned_user_id', 'issue_fixed')
    def _compute_issue_fixed_cloud_visible(self):
        """
        Toggle visible if:
        - Ticket is in 'In Progress'
        - Current user is:
            • The assigned user, OR
            • A Cloud Engineer (group), OR
            • The department manager of the assigned user (via employee.parent_id)
        - Issue not already resolved
        """
        cloud_engineer_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer', raise_if_not_found=False)
        is_cloud_engineer = cloud_engineer_group and self.env.user in cloud_engineer_group.users

        for ticket in self:
            in_progress = ticket.stage_id and ticket.stage_id.name == 'In Progress'
            is_assignee = ticket.assigned_user_id and ticket.assigned_user_id.id == self.env.uid
            not_resolved = ticket.issue_fixed != 'yes'

            # Check if current user is the department manager of the assignee
            is_manager_of_assignee = False
            if ticket.assigned_user_id and ticket.assigned_user_id.employee_id:
                assignee_employee = ticket.assigned_user_id.employee_id
                if assignee_employee.parent_id and assignee_employee.parent_id.user_id:
                    is_manager_of_assignee = assignee_employee.parent_id.user_id.id == self.env.uid

            ticket.issue_fixed_cloud_visible = (
                in_progress and
                not_resolved and
                (is_assignee or is_cloud_engineer or is_manager_of_assignee)
            )

    @api.depends('message_ids.tracking_value_ids')
    def _compute_resolved_by(self):
        if self.env.context.get('skip_resolved_by_compute'):
            return
        Tracking = self.env['mail.tracking.value']
        for ticket in self:
            tracking = Tracking.search([
                ('mail_message_id.model', '=', self._name),
                ('mail_message_id.res_id', '=', ticket.id),
                ('field_id.name', '=', 'issue_fixed'),
                ('new_value_char', '=', 'Yes')
            ], order='id desc', limit=1)
            if tracking and tracking.mail_message_id.author_id:
                user = self.env['res.users'].search([('partner_id', '=', tracking.mail_message_id.author_id.id)], limit=1)
                ticket.resolved_by = user.id if user else False
            else:
                ticket.resolved_by = False

    @api.depends('message_ids.tracking_value_ids')
    def _compute_resolved_date(self):
        Tracking = self.env['mail.tracking.value']
        for ticket in self:
            tracking = Tracking.search([
                ('mail_message_id.model', '=', self._name),
                ('mail_message_id.res_id', '=', ticket.id),
                ('field_id.name', '=', 'issue_fixed'),
                ('new_value_char', '=', 'Yes')
            ], order='id desc', limit=1)
            ticket.resolved_date = tracking.create_date if tracking else False