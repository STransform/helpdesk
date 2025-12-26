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
    
    # Related field for view visibility checks
    stage_id_name = fields.Char(related='stage_id.name', string='Stage Name', store=True)

    # Override quantity (not required)
    #quantity = fields.Integer(string='Quantity', required=False, default=1)
    formally_assigned = fields.Boolean(
        string='Formally Assigned',
        default=False,
        help='True when ticket is assigned via Assign button (not auto)'
    )

    escalated = fields.Boolean(string="Escalated", default=False)
    escalated_to_ceo = fields.Boolean(string="Escalated to CEO", default=False)
    escalated_by = fields.Many2one('res.users', string="Escalated By")

    # Visibility flags
    can_assign = fields.Boolean(compute='_compute_action_visibility', store=False)
    can_escalate = fields.Boolean(compute='_compute_action_visibility', store=False)
    can_escalate_to_ceo = fields.Boolean(compute='_compute_action_visibility', store=False)

    is_cloud_engineer = fields.Boolean(compute='_compute_is_cloud_engineer', store=False)
    is_cloud_finance = fields.Boolean(compute='_compute_is_cloud_finance', store=False)
    is_cloud_manager = fields.Boolean(compute='_compute_is_cloud_manager', store=False)

    is_assignee = fields.Boolean(
        string="Is Current Assignee",
        compute='_compute_is_assignee',
        search='_search_is_assignee',
    )
    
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
            # Assign to Cloud Engineer Group (first available or random, but typically left unassigned in pool, 
            # OR assigned to a specific default user if required. 
            pass 
            
        elif issue_type == 'financial':
            # Assign to Finance Officer Group
            pass

        elif issue_type == 'management':
            # Assign to Cloud Manager Group
            pass

        return ticket

    def action_assign_to_me(self):
        """Allow Cloud Engineers/Officers to pick up the ticket."""
        self.ensure_one()
        self.write({
            'assigned_user_id': self.env.user.id,
            'stage_id': self.env.ref('odoo_website_helpdesk.stage_progress').id
        })
    @api.depends_context('uid')
    def _compute_is_cloud_engineer(self):
        engineer_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer')
        for rec in self:
            rec.is_cloud_engineer = engineer_group and self.env.user in engineer_group.users

    @api.depends_context('uid')
    def _compute_is_cloud_finance(self):
        finance_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_finance')
        for rec in self:
            rec.is_cloud_finance = finance_group and self.env.user in finance_group.users

    @api.depends_context('uid')
    def _compute_is_cloud_manager(self):
        manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager')
        for rec in self:
            rec.is_cloud_manager = manager_group and self.env.user in manager_group.users

    @api.depends('assigned_user_id', 'stage_id.name', 'issue_fixed')
    def _compute_is_assignee(self):
        for rec in self:
            rec.is_assignee = (
                rec.assigned_user_id and
                rec.assigned_user_id.id == self.env.uid and
                rec.stage_id.name == 'In Progress' and
                rec.issue_fixed != 'yes'
            )

    def _search_is_assignee(self, operator, value):
        if operator in ('=', '!=') and value in (True, False):
            op = '==' if operator == '=' else '!='
            return [
                '&', '&', '&',
                ('assigned_user_id', op, self.env.uid),
                ('stage_id.name', '=', 'In Progress'),
                ('issue_fixed', '!=', 'yes')
            ]
        return [('id', '=', False)]

    @api.depends('stage_id.name', 'issue_type', 'assigned_user_id', 'formally_assigned', 'issue_fixed', 'escalated', 'escalated_to_ceo')
    def _compute_action_visibility(self):
        for ticket in self:
            in_progress = ticket.stage_id.name == 'In Progress'
            not_resolved = ticket.issue_fixed != 'yes'

            # Technical: Cloud Engineer can Assign
            ticket.can_assign = (
                ticket.issue_type == 'technical' and
                in_progress and
                not_resolved and
                not ticket.formally_assigned and
                ticket.is_cloud_engineer
            )

            # Technical: Assignee can Escalate to Manager
            ticket.can_escalate = (
                ticket.issue_type == 'technical' and
                in_progress and
                ticket.formally_assigned and
                ticket.is_assignee and
                not_resolved and
                not ticket.escalated
            )

            # Financial: Finance Officer can Escalate to Manager
            ticket.can_escalate = ticket.can_escalate or (
                ticket.issue_type == 'financial' and
                in_progress and
                not_resolved and
                ticket.is_cloud_finance and
                not ticket.escalated
            )

            # Management: Cloud Manager can Escalate to CEO
            ticket.can_escalate_to_ceo = (
                ticket.issue_type == 'management' and
                in_progress and
                not_resolved and
                ticket.is_cloud_manager and
                not ticket.escalated_to_ceo
            )
    def action_escalate_to_manager(self):
        """Escalate to the current user's Department Manager."""
        self.ensure_one()
        if not self.env.user.employee_id or not self.env.user.employee_id.parent_id:
            raise ValidationError(_("You do not have a manager set in your Employee profile."))
        
        manager_user = self.env.user.employee_id.parent_id.user_id
        if not manager_user:
            raise ValidationError(_("Your manager does not have a related User linked."))

        self.write({
            'assigned_user_id': manager_user.id,
            'escalated': True,
            'escalated_by': self.env.user.id
        })

    def action_escalate_to_ceo(self):
        """Escalate to the CEO."""
        self.ensure_one()
        # Strategy: Get parent of current assignee (who is likely a manager)
        if not self.assigned_user_id.employee_id or not self.assigned_user_id.employee_id.parent_id:
             raise ValidationError(_("The current assignee does not have a manager to escalate to."))
        
        ceo_user = self.assigned_user_id.employee_id.parent_id.user_id
        if not ceo_user:
             raise ValidationError(_("The CEO (Manager's Manager) does not have a related User linked."))
        
        self.write({
            'assigned_user_id': ceo_user.id,
            'escalated_to_ceo': True
        })

    def action_resolve(self):
        """Mark ticket as Done/Fixed."""
        self.ensure_one()
        done_stage = self.env.ref('odoo_website_helpdesk.stage_done', raise_if_not_found=False) or \
                     self.env['ticket.stage'].search([('name', '=', 'Done')], limit=1)
        
        self.write({
            'issue_fixed': 'yes',
            'stage_id': done_stage.id if done_stage else self.stage_id.id,
            'resolved_by': self.env.user.id,
            'resolved_date': fields.Datetime.now()
        })

    def write(self, vals):
        """
        When moving ticket to 'In Progress':
        - Auto-assign to current user if not already assigned
        - Set formally_assigned = False (since it's auto, not via Assign button)
        """
        if 'stage_id' in vals:
            new_stage = self.env['ticket.stage'].browse(vals['stage_id'])
            if new_stage.name == 'In Progress':
                for rec in self:
                    if not rec.assigned_user_id:  # Only if no one is assigned yet
                        vals['assigned_user_id'] = self.env.user.id
                        vals['formally_assigned'] = False

        # Call super to actually write the values
        return super(TicketHelpdeskCloud, self).write(vals)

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
    
    @api.model
    def get_cloud_portal_dashboard_data(self):
        """
        Dashboard data for Cloud tickets.
        - Portal customers: see their own tickets
        - Internal cloud staff: see ALL cloud tickets
        """
        self = self.sudo()  # Always sudo to bypass record rules

        # Base domain: all cloud tickets
        domain = []

        # If it's a portal customer → restrict to their own tickets
        if self.env.user.has_group('base.group_portal') and not self.env.user.has_group('base.group_user'):
            partner = self.env.user.partner_id
            if not partner:
                return {}
            domain = [('customer_id', '=', partner.id)]

        # Internal cloud users see everything → domain stays empty

        # Total tickets
        total = self.search_count(domain)

        # In Progress
        in_progress = self.search_count(domain + [('stage_id.name', '=', 'In Progress')])

        # Resolved
        resolved = self.search_count(domain + [('stage_id.name', 'in', ['Done', 'Closed'])])

        # Pending
        pending = total - in_progress - resolved

        # By Issue Type
        issue_data = self.read_group(domain, ['issue_type'], ['issue_type'])
        by_issue_type = {
            'labels': [x.get('issue_type') or 'Unknown' for x in issue_data],
            'datasets': [{'data': [x.get('issue_type_count', 0) for x in issue_data], 'label': 'Tickets'}]
        }

        # By Cloud Service Type
        service_data = self.read_group(domain, ['cloud_service_type'], ['cloud_service_type'])
        by_service_type = {
            'labels': [x.get('cloud_service_type') or 'Other' for x in service_data],
            'datasets': [{'data': [x.get('cloud_service_type_count', 0) for x in service_data], 'label': 'Tickets'}]
        }

        # By Severity
        severity_data = self.read_group(domain, ['severity'], ['severity'])
        severity_labels = [(x.get('severity') or 'normal').title() for x in severity_data]
        severity_counts = [x.get('severity_count', 0) for x in severity_data]
        by_severity = {
            'labels': severity_labels,
            'datasets': [{'data': severity_counts, 'label': 'Tickets'}]
        }

        return {
            'total': total,
            'in_progress': in_progress,
            'resolved': resolved,
            'pending': pending,
            'by_issue_type': by_issue_type,
            'by_service_type': by_service_type,
            'by_severity': by_severity,
        }


class CloudAssignTicketWizard(models.TransientModel):
    _name = 'cloud.assign.ticket.wizard'
    _description = 'Assign Cloud Ticket'

    # ticket_id = fields.Many2one('ticket.helpdesk.cloud', required=True)
    assigned_user_id = fields.Many2one('res.users', string="Assign To", required=True)
    reason = fields.Text(string="Reason")

    def action_assign_ticket(self):
        self.ensure_one()
        vals = {
            'assigned_user_id': self.assigned_user_id.id,
            'reason': self.reason or False,
            'formally_assigned': True,
        }
        self.ticket_id.write(vals)
        return {'type': 'ir.actions.act_window_close'}

class CloudEscalateWizard(models.TransientModel):
    _name = 'cloud.escalate.wizard'
    _description = 'Escalate Cloud Ticket to Manager'

    ticket_id = fields.Many2one('ticket.helpdesk.cloud', required=True)
    reason = fields.Text(required=True)

    def action_escalate(self):
        self.ensure_one()
        if not self.env.user.employee_id.parent_id:
            raise ValidationError("You don't have a manager defined.")
        manager = self.env.user.employee_id.parent_id.user_id
        if not manager:
            raise ValidationError("Your manager has no linked user.")
        self.ticket_id.write({
            'assigned_user_id': manager.id,
            'escalated': True,
            'escalated_by': self.env.user.id,
            'reason': self.reason,
        })
        return {'type': 'ir.actions.act_window_close'}

class CloudEscalateToCeoWizard(models.TransientModel):
    _name = 'cloud.escalate.to.ceo.wizard'
    _description = 'Escalate Cloud Ticket to CEO'

    ticket_id = fields.Many2one('ticket.helpdesk.cloud', required=True)
    reason = fields.Text(required=True)

    def action_escalate_to_ceo(self):
        self.ensure_one()
        ceo_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager')  # or your CEO group
        ceo = ceo_group.users[:1]
        if not ceo:
            raise ValidationError("No CEO defined.")
        self.ticket_id.write({
            'assigned_user_id': ceo.id,
            'escalated_to_ceo': True,
            'reason': self.reason,
        })
        return {'type': 'ir.actions.act_window_close'}