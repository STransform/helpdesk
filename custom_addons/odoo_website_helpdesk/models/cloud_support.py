from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime,timedelta
import pytz

class TicketHelpdeskCloud(models.Model):
    """
    Cloud Services Support Ticket Model
    Inherits from ticket.helpdesk logic but stores in a separate table.
    """
    _name = 'ticket.helpdesk.cloud'
    _description = 'Cloud Services Support Ticket'
    _inherit = ['ticket.helpdesk','mail.thread', 'mail.activity.mixin']

    # --- Cloud Specific Fields ---
    issue_type = fields.Selection([
        ('technical', 'Technical Issue'),
        ('financial', 'Financial Issue'),
        ('management', 'Management Issue')
    ], string='Issue Type', help='Type of issue to determine routing.', tracking=True, required=True)

    # Visibility field for Issue Resolved toggle in Kanban/Form
    issue_fixed_cloud_visible = fields.Boolean(
        string="Issue Fixed Visible (Cloud)",
        compute='_compute_issue_fixed_cloud_visible',
        store=False
    )
    
    # Related field for view visibility checks
    stage_id_name = fields.Char(related='stage_id.name', string='Stage Name', store=True)

    # Override quantity (not required)
    quantity = fields.Integer(string='Quantity', required=False, default=1)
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

    assigned_badge_visible = fields.Boolean(
        string="Show Assigned Badge",
        compute='_compute_assigned_badge_visible',
        store=False
    )
    escalated_badge_visible = fields.Boolean(
        string="Show Escalated Badge",
        compute='_compute_escalated_badge_visible',
        store=False
    )

    project_name = fields.Char(string="Organization / Project Name")
    tenant_id= fields.Char(string="Project ID")
    # Technical-specific fields
    affected_component = fields.Selection([
        ('vm', 'Virtual Machine / Instance'),
        ('storage', 'Storage'),
        ('network', 'Networking (VPC, Router, Floating IP)'),
        ('other', 'Other'),
    ], string="Affected Component(s)")
    instance_ids = fields.Char(string="VM / Instance ID(s)")
    error_logs = fields.Text(string="Error Messages / Logs")
    issue_time = fields.Datetime(string="Time of Issue Occurrence")

    # Financial-specific fields
    invoice_id = fields.Char(string="Invoice / Transaction ID")
    billing_period = fields.Char(string="Billing Period")
    billing_description = fields.Text(string="Billing Issue Description")

    # Management-specific fields
   
    management_reason = fields.Text(string="Reason for Management Attention")
    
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

        # Auto-assign based on issue_type AFTER creation
        issue_type = ticket.issue_type
        assigned_user = False

        if issue_type == 'technical':
            engineer_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer', raise_if_not_found=False)
            if engineer_group and engineer_group.users:
                assigned_user = engineer_group.users[0]

        elif issue_type == 'financial':
            # ROUTING FIX: Financial issues go to Cloud Manager first
            manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager', raise_if_not_found=False)
            if manager_group and manager_group.users:
                assigned_user = manager_group.users[0]

        elif issue_type == 'management':
            manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager', raise_if_not_found=False)
            if manager_group and manager_group.users:
                assigned_user = manager_group.users[0]

        if assigned_user:
            # Use context to mark this as auto-assign (not formal/manual)
            ticket.with_context(auto_assign_on_create=True).write({
                'assigned_user_id': assigned_user.id,
                'formally_assigned': False,  # Important: remains False on creation
            })

        return ticket
    
    def action_assign_to_me(self):
        """Allow Cloud Engineers/Officers to pick up the ticket."""
        self.ensure_one()
        progress_stage = self.env.ref('odoo_website_helpdesk.stage_progress')
        self.write({
            'assigned_user_id': self.env.user.id,
            'stage_id': progress_stage.id if progress_stage else False,
            'formally_assigned': True,  # This triggers badge + hides Assign button
        })
    
    @api.depends('assigned_user_id', 'issue_type', 'stage_id.name', 'formally_assigned')
    def _compute_assigned_badge_visible(self):
        for ticket in self:
            in_progress = ticket.stage_id.name == 'In Progress' if ticket.stage_id else False
            ticket.assigned_badge_visible = (
                in_progress
                and bool(ticket.assigned_user_id)
                and ticket.issue_type == 'technical'
                and ticket.formally_assigned == True  # Only if manually assigned
                and not ticket.escalated
                and not ticket.escalated_to_ceo
                )
    
    @api.depends('escalated', 'escalated_to_ceo', 'stage_id.name')
    def _compute_escalated_badge_visible(self):
        for ticket in self:
            in_progress = ticket.stage_id.name == 'In Progress' if ticket.stage_id else False
            ticket.escalated_badge_visible = (
                in_progress and (ticket.escalated or ticket.escalated_to_ceo)
            )
    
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

    def action_assign_ticket(self):
        """Open the assignment wizard."""
        self.ensure_one()
        return {
            'name': _('Assign Ticket'),
            'type': 'ir.actions.act_window',
            'res_model': 'cloud.assign.ticket.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id}
        }

    @api.depends('stage_id.name', 'issue_type', 'assigned_user_id', 'issue_fixed', 'is_cloud_engineer', 
             'is_assignee', 'is_cloud_finance', 'is_cloud_manager', 'escalated', 'escalated_to_ceo', 'formally_assigned')
    def _compute_action_visibility(self):
        for ticket in self:
            in_progress = ticket.stage_id.name == 'In Progress' if ticket.stage_id else False
            not_resolved = ticket.issue_fixed != 'yes'

            # Default values
            ticket.can_assign = False
            ticket.can_escalate = False
            ticket.can_escalate_to_ceo = False

            if ticket.issue_type == 'technical':
                # Assign button visible ONLY if:
                # - In Progress
                # - Not resolved
                # - Cloud Engineer viewing
                # - AND NOT yet formally/manually assigned
                ticket.can_assign = (
                    in_progress
                    and ticket.is_cloud_engineer
                    and not_resolved
                    and not ticket.formally_assigned  # Hide after manual assign
                )
            elif ticket.issue_type == 'financial':
                # Manager can assign financial tickets to Finance Team
                ticket.can_assign = (
                    in_progress
                    and ticket.is_cloud_manager
                    and not_resolved
                    # Manager can re-assign if needed, or stick to same logic
                )

            # Escalate to Manager logic
            can_escalate_tech = (
                ticket.issue_type == 'technical'
                and in_progress
                and ticket.is_assignee
                and not ticket.escalated
            )
            can_escalate_fin = (
                ticket.issue_type == 'financial'
                and in_progress
                and ticket.is_cloud_finance
                and not ticket.escalated
            )
            ticket.can_escalate = (can_escalate_tech or can_escalate_fin) and not_resolved

            # Escalate to CEO
            is_manager = ticket.is_cloud_manager
            ticket.can_escalate_to_ceo = (
                (ticket.issue_type == 'management' or ticket.escalated)
                and in_progress
                and is_manager
                and not ticket.escalated_to_ceo
                and not_resolved
            )
    
    @api.depends('stage_id.name', 'assigned_user_id', 'issue_fixed')
    def _compute_issue_fixed_cloud_visible(self):
        """
        Visible at all stages except Draft.
        Restricted to relevant users.
        """
        cloud_engineer_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer', raise_if_not_found=False)
        is_cloud_engineer = cloud_engineer_group and self.env.user in cloud_engineer_group.users

        # Check for CEO
        ceo_group = self.env.ref('odoo_website_helpdesk.helpdesk_ceo', raise_if_not_found=False)
        is_ceo = ceo_group and self.env.user in ceo_group.users

        for ticket in self:
            is_draft = ticket.stage_id and ticket.stage_id.name == 'Inbox'
            is_assignee = ticket.assigned_user_id and ticket.assigned_user_id.id == self.env.uid
            
            # Check if current user is the department manager of the assignee
            is_manager_of_assignee = False
            if ticket.assigned_user_id and ticket.assigned_user_id.employee_id:
                assignee_employee = ticket.assigned_user_id.employee_id
                if assignee_employee.parent_id and assignee_employee.parent_id.user_id:
                    is_manager_of_assignee = assignee_employee.parent_id.user_id.id == self.env.uid

            # Visible if NOT Draft AND (Assignee OR Engineer OR Manager OR Finance OR CEO)
            # For Finance tickets, allows Finance officers.
            is_relevant_user = (
                is_assignee or 
                is_cloud_engineer or 
                is_manager_of_assignee or 
                ticket.is_cloud_finance or 
                ticket.is_cloud_manager or
                is_ceo
            )

            ticket.issue_fixed_cloud_visible = (
                not is_draft and
                is_relevant_user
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
    def get_cloud_portal_dashboard_data(self, filter_issue_type='all'):
        self = self.sudo()
        user = self.env.user

        # Initialize flags
        is_engineer = False
        is_finance = False
        is_manager = False
        domain = []
        if user.has_group('base.group_portal') and not user.has_group('base.group_user'):
            partner = user.partner_id
            if not partner:
                return self._empty_dashboard_data()
            domain = [('customer_id', '=', partner.id)]
            filter_issue_type = 'all'  # No filter for portal

        # Internal users: role-based base domain
        else:
            is_engineer = user.has_group('odoo_website_helpdesk.helpdesk_cloud_engineer')
            is_finance = user.has_group('odoo_website_helpdesk.helpdesk_cloud_finance')
            # Manager includes CEO for dashboard purposes
            is_manager = user.has_group('odoo_website_helpdesk.helpdesk_cloud_manager') or \
                         user.has_group('odoo_website_helpdesk.helpdesk_ceo')

            if is_engineer and not (is_finance or is_manager):
                domain = [('issue_type', '=', 'technical')]
                filter_issue_type = 'technical'
            elif is_finance and not is_manager:
                domain = [('issue_type', '=', 'financial')]
                filter_issue_type = 'financial'
            else:
                # Manager/CEO: apply filter if not 'all'
                if filter_issue_type != 'all':
                    domain = [('issue_type', '=', filter_issue_type)]

        # Apply filter if not already forced by role
        if filter_issue_type != 'all' and not any(d for d in domain if d[0] == 'issue_type'):
            domain += [('issue_type', '=', filter_issue_type)]

        # Counts (always based on current domain)
        total = self.search_count(domain)
        in_progress = self.search_count(domain + [('stage_id.name', '=', 'In Progress')])
        resolved = self.search_count(domain + [('stage_id.name', 'in', ['Done', 'Closed'])])
        pending = total - in_progress - resolved

        # Determine dashboard mode
        dashboard_mode = 'portal'
        if user.has_group('base.group_user'):
            if is_engineer and not (is_finance or is_manager):
                dashboard_mode = 'engineer'
            elif is_finance and not is_manager:
                dashboard_mode = 'finance'
            elif is_manager:
                dashboard_mode = 'manager'

        # Decide what to show in Pie/Bar charts
        is_filtered_by_one_type = (dashboard_mode == 'manager' and filter_issue_type != 'all') or \
                                dashboard_mode in ['engineer', 'finance']

        if is_filtered_by_one_type:
            # Show by Stage: Total, In Progress, Resolved
            stage_labels = ['Total', 'In Progress', 'Resolved']
            stage_data = [total, in_progress, resolved]

            by_issue_type = {
                'labels': stage_labels,
                'datasets': [{
                    'label': 'Tickets',
                    'data': stage_data
                }]
            }
        else:
            # Show by Issue Type (only when "All" is selected for manager, or portal)
            issue_data = self.read_group(domain, ['issue_type'], ['issue_type'])
            by_issue_type = {
                'labels': [x['issue_type'] or 'Unknown' for x in issue_data],
                'datasets': [{
                    'data': [x['issue_type_count'] for x in issue_data],
                    'label': 'Tickets'
                }]
            }

        # Severity chart (same for everyone)
        severity_data = self.read_group(domain, ['severity'], ['severity'])
        severity_labels = [(x['severity'] or 'normal').title() for x in severity_data]
        by_severity = {
            'labels': severity_labels,
            'datasets': [{
                'data': [x['severity_count'] for x in severity_data],
                'label': 'Tickets by Severity'
            }]
        }

        return {
            'total': total,
            'in_progress': in_progress,
            'resolved': resolved,
            'pending': pending,
            'by_issue_type': by_issue_type or self._empty_chart(),
            'by_severity': by_severity or self._empty_chart(),
            'dashboard_mode': dashboard_mode,
            'current_filter': filter_issue_type,
        }
    def _empty_chart(self):
        return {
            'labels': ['No Data'],
            'datasets': [{'data': [1], 'label': 'Tickets'}]
        }
    @api.model
    def action_print_dashboard_report(self, period, date_from=None, date_to=None, stage_id=False):
        domain = []
        if period == 'custom':
            domain += [('create_date', '>=', date_from), ('create_date', '<=', str(date_to) + ' 23:59:59')]
        elif period != 'all':
            days = int(period)
            date_from_obj = fields.Date.today() - timedelta(days=days)
            domain += [('create_date', '>=', date_from_obj)]

        if stage_id:
            domain += [('stage_id', '=', stage_id)]

        ticket_ids = self.search(domain).ids

        period_label = {
            '7': 'Last 7 Days',
            '30': 'Last 30 Days',
            '90': 'Last 3 Months',
            '365': 'Last Year',
            'custom': f'{date_from} to {date_to}',
            'all': 'All Time',
        }.get(period, 'Selected Period')

        return {
            'type': 'ir.actions.report',
            'report_name': 'odoo_website_helpdesk.report_ticket_helpdesk_cloud_template',
            'model': 'ticket.helpdesk.cloud',
            'report_type': 'qweb-pdf',
            'context': {
                'report_data': {
                    'ticket_ids': ticket_ids,
                    'date_from': date_from,
                    'date_to': date_to or fields.Date.today(),
                    'period_label': period_label,
                }
            }
        }
    def _empty_dashboard_data(self):
        empty_chart = {'labels': ['No Data'], 'datasets': [{'data': [1], 'label': 'Tickets'}]}
        return {
            'total': 0, 'in_progress': 0, 'resolved': 0, 'pending': 0,
            'by_issue_type': empty_chart,
            'by_severity': empty_chart,
        }
    def _send_notification(self, title, message, user_ids=None):
        """Helper to send custom notification to specific users or group"""
        if not user_ids:
            return

        for user in user_ids:
            self.env['custom.notification'].sudo().create({
                'title': title,
                'message': message,
                'user_id': user.id,
                'action_model': self._name,
                'action_res_id': self.id,
            })
    def _send_assignment_notification(self, old_user_id=None):
        """Notify when ticket is manually assigned (not during escalation)"""
        new_user = self.assigned_user_id
        if not new_user:
            return

        title = _("Cloud Ticket Assigned to You")
        message = _(
            "Ticket {ticket_name} ({issue_type}) has been assigned to you.\n"
            "Subject: {subject}\n"
            "Assigned by: {assigner}"
        ).format(
            ticket_name=self.name,
            issue_type=dict(self._fields['issue_type'].selection).get(self.issue_type),
            subject=self.subject or "No subject",
            assigner=self.env.user.name,
        )

        # Notify new assignee
        self._send_notification(title, message, user_ids=[new_user])

        # Optional: notify old assignee
        if old_user_id and old_user_id != new_user.id:
            old_user = self.env['res.users'].browse(old_user_id)
            if old_user:
                self._send_notification(
                    title=_("Ticket Reassigned"),
                    message=_("Ticket {ticket_name} has been reassigned from you to {new_user}.").format(
                        ticket_name=self.name,
                        new_user=new_user.name
                    ),
                    user_ids=[old_user]
                )

    def _send_escalation_notification(self, target_group_ref, reason=None):
        """Notify group when escalated"""
        group = self.env.ref(target_group_ref, raise_if_not_found=False)
        if not group or not group.users:
            return

        title = _("Cloud Ticket Escalated")
        message = _(
            "Ticket {ticket_name} ({issue_type}) has been escalated.\n"
            "Subject: {subject}\n"
            "Escalated by: {escalator}\n"
            "{reason}"
        ).format(
            ticket_name=self.name,
            issue_type=dict(self._fields['issue_type'].selection).get(self.issue_type),
            subject=self.subject or "No subject",
            escalator=self.env.user.name,
            reason=f"Reason: {reason}\n" if reason else ""
        )

        self._send_notification(title, message, user_ids=group.users)

    def _send_resolution_notification(self):
        """Notify customer or relevant team when resolved"""
        # Example: notify the customer via portal or email
        # Or notify the original requester
        title = _("Cloud Ticket Resolved")
        message = _(
            "Good news! Your ticket {ticket_name} has been resolved.\n"
            "Issue Type: {issue_type}\n"
            "Resolved by: {resolver}"
        ).format(
            ticket_name=self.name,
            issue_type=dict(self._fields['issue_type'].selection).get(self.issue_type),
            resolver=self.env.user.name,
        )
        self.message_post(body=message, subject=title)

    # Hook into write to trigger notifications
    def write(self, vals):
        # Track old assignee for notification
        old_assigned = {t.id: t.assigned_user_id.id for t in self}

        # Detect if this write is part of an escalation (set by wizards)
        is_escalation = self.env.context.get('from_escalation', False)
        is_auto_assign = self.env.context.get('from_auto_assign', False)

        res = super().write(vals)

        # Assignment notification only for manual assignments (not auto or escalation)
        if 'assigned_user_id' in vals and not (is_escalation or is_auto_assign):
            for ticket in self:
                old_id = old_assigned.get(ticket.id)
                if old_id != ticket.assigned_user_id.id:
                    ticket._send_assignment_notification(old_id)

        # Escalation notifications
        if 'escalated' in vals and vals.get('escalated'):
            for ticket in self:
                if ticket.issue_type == 'financial':
                    ticket._send_escalation_notification('odoo_website_helpdesk.helpdesk_cloud_finance', reason=ticket.reason)
                elif ticket.issue_type == 'technical':
                    ticket._send_escalation_notification('odoo_website_helpdesk.helpdesk_cloud_manager', reason=ticket.reason)

        if 'escalated_to_ceo' in vals and vals.get('escalated_to_ceo'):
            for ticket in self:
                ticket._send_escalation_notification('odoo_website_helpdesk.helpdesk_ceo', reason=ticket.reason)

        return res
    def action_escalate(self):
        """Open the escalate to manager wizard."""
        self.ensure_one()
        return {
            'name': _('Escalate to Manager'),
            'type': 'ir.actions.act_window',
            'res_model': 'cloud.escalate.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id},
        }

    def action_escalate_to_ceo(self):
        """Open the escalate to CEO wizard."""
        self.ensure_one()
        return {
            'name': _('Escalate to CEO'),
            'type': 'ir.actions.act_window',
            'res_model': 'cloud.escalate.to.ceo.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id},
        }
    
    def toggle_issue_fixed(self):
        """Allow Finance users to resolve escalated financial cloud tickets without validation error"""
        done_stage = self.env['ticket.stage'].search([('name', '=', 'Done')], limit=1)
        if not done_stage:
            done_stage = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)

        finance_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_finance')

        for ticket in self:
            old_value = ticket.issue_fixed
            new_value = 'yes' if old_value in (False, 'no') else 'no'

            # Special case: Financial escalated ticket resolved by Finance user
            if (ticket.issue_type == 'financial' and
                ticket.escalated and
                new_value == 'yes' and
                finance_group and self.env.user in finance_group.users):

                # Bypass parent validation completely using sudo()
                ticket.sudo().write({
                    'issue_fixed': 'yes',
                    'stage_id': done_stage.id if done_stage else False,
                })
                # Send notification (added in part 2 below)
                ticket._send_resolution_notification()
                continue

            # Normal behavior for all other cases
            vals = {'issue_fixed': new_value}
            if new_value == 'yes' and done_stage:
                vals['stage_id'] = done_stage.id

            ticket.with_context(
                tracking_disable=False,
                mail_create_nolog=True,
                mail_create_nosubscribe=True,
                skip_resolved_by_compute=True
            ).write(vals)

class CloudAssignTicketWizard(models.TransientModel):
    _name = 'cloud.assign.ticket.wizard'
    _description = 'Assign Cloud Ticket'

    ticket_id = fields.Many2one('ticket.helpdesk.cloud', required=True)
    assigned_user_id = fields.Many2one('res.users', string="Assign To", required=True)
    reason = fields.Text(string="Reason")
    
    # Filter users based on issue type
    available_user_ids = fields.Many2many('res.users', compute='_compute_available_users')

    @api.depends('ticket_id')
    def _compute_available_users(self):
        for wizard in self:
            issue_type = wizard.ticket_id.issue_type
            domain = []
            if issue_type == 'financial':
                 group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_finance', raise_if_not_found=False)
                 domain = [('id', 'in', group.users.ids)] if group else []
            elif issue_type == 'technical':
                 group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer', raise_if_not_found=False)
                 domain = [('id', 'in', group.users.ids)] if group else []
            # For management or others, maybe allow all internal users or cloud managers?
            # Let's default to Cloud Managers + current type group if not specified
            else:
                 group_eng = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer', raise_if_not_found=False)
                 group_fin = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_finance', raise_if_not_found=False)
                 group_mgr = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager', raise_if_not_found=False)
                 ids = []
                 if group_eng: ids += group_eng.users.ids
                 if group_fin: ids += group_fin.users.ids
                 if group_mgr: ids += group_mgr.users.ids
                 domain = [('id', 'in', list(set(ids)))]
            
            wizard.available_user_ids = self.env['res.users'].search(domain)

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

        self.ticket_id.with_context(from_escalation=True).write({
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
        ceo_group = self.env.ref('odoo_website_helpdesk.helpdesk_ceo', raise_if_not_found=False)
        if not ceo_group:
            ceo_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager')
        
        ceo = ceo_group.users[:1] if ceo_group and ceo_group.users else False
        if not ceo:
            raise ValidationError("No CEO defined.")

        self.ticket_id.with_context(from_escalation=True).write({
            'assigned_user_id': ceo[0].id,
            'escalated_to_ceo': True,
            'reason': self.reason,
        })
        return {'type': 'ir.actions.act_window_close'}


class CloudAffectedComponent(models.Model):
    _name = 'cloud.affected.component'
    _description = 'Cloud Affected Components'

    name = fields.Char(string="Component", required=True)
    code = fields.Char(string="Code")  # e.g., vm, storage, network

    _sql_constraints = [
        ('name_uniq', 'unique (name)', 'Component name must be unique!')
    ]