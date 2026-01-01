from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime, timedelta

class TicketHelpdeskSoftware(models.Model):
    _name = 'ticket.helpdesk.software'
    _description = 'Software Support Ticket'
    _inherit = ['ticket.helpdesk', 'mail.thread', 'mail.activity.mixin']

    # Software Specific Fields
    company_name = fields.Char(string='Company Name')
    project_type = fields.Selection([
        ('in_house', 'In-House Project'),
        ('outsourced', 'Outsourced Project')
    ], string='Project Type', required=True, default='in_house')
    project_module_names = fields.Char(string='Project / Module Names')
    stage_id_name = fields.Char(related='stage_id.name', string='Stage Name', readonly=True)
    
    # Workflow Roles
    scrum_master_id = fields.Many2one('res.users', string='Scrum Master', tracking=True)
    developer_id = fields.Many2one('res.users', string='Developer', tracking=True)
    quantity = fields.Integer(string='Quantity', required=False, default=1)
    project_task_id = fields.Many2one('project.task', string='Related Task', ondelete='set null', readonly=True)
    
    # Visibility / Access Flags
    is_pm_manager = fields.Boolean(compute='_compute_is_pm_manager')
    is_scrum_master = fields.Boolean(compute='_compute_is_scrum_master')
    is_developer = fields.Boolean(compute='_compute_is_developer')
    
    can_assign_scrum = fields.Boolean(compute='_compute_action_visibility')
    can_assign_dev = fields.Boolean(compute='_compute_action_visibility')
    # Visibility flag for the Issue Fixed toggle in Kanban
    issue_fixed_software_visible = fields.Boolean(
        string="Issue Fixed Visible (Software)",
        compute='_compute_issue_fixed_software_visible',
        store=False
             )
    assigned_badge_visible = fields.Boolean(compute='_compute_assigned_badge_visible')
    software_project_id = fields.Many2one(
        'project.project',
        string='Software Support Project',
        compute='_compute_software_project',
        store=False  # No need to store, computed on the fly
    )
    can_reply_outsourced = fields.Boolean(
        compute='_compute_can_reply_outsourced',
        string="Can Reply (Outsourced)"
    )
    has_pm_reply = fields.Boolean(
        string="Has PM Reply",
        compute='_compute_has_pm_reply',
        store=True  # Important: store it so it's available in Kanban without lag
    )
    
    @api.model
    def create(self, vals):
        # Set Draft stage if not provided
        if 'stage_id' not in vals:
            draft_stage = self.env.ref('odoo_website_helpdesk.stage_draft', raise_if_not_found=False)
            if draft_stage:
                vals['stage_id'] = draft_stage.id

        # Generate sequence
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('ticket.helpdesk.software') or _('New')

        # Create the ticket
        ticket = super(TicketHelpdeskSoftware, self).create(vals)

        # Auto-assign to PM (your previous fix)
        pm_group = self.env.ref('odoo_website_helpdesk.helpdesk_software_manager', raise_if_not_found=False)
        if pm_group and pm_group.users and not ticket.assigned_user_id:
            pm_user = pm_group.users[0]  # or implement round-robin later
            ticket.with_context(auto_assign_on_create=True).write({
                'assigned_user_id': pm_user.id,
            })

        # Send notification to ALL Project Managers on creation
        ticket._send_creation_notification()

        return ticket
    
    def _send_creation_notification(self):
        """Notify all Software Project Managers when a new ticket is created"""
        pm_group = self.env.ref('odoo_website_helpdesk.helpdesk_software_manager', raise_if_not_found=False)
        if not pm_group or not pm_group.users:
            return

        title = _("New Software Support Ticket Created")
        message = _(
            "A new software support ticket has been submitted.\n"
            "Ticket: {ticket_name}\n"
            "Subject: {subject}\n"
            "Customer: {customer}\n"
            "Project Type: {project_type}\n\n"
            "Please review and assign a Scrum Master if needed."
        ).format(
            ticket_name=self.name,
            subject=self.subject or "No subject",
            customer=self.customer_name or "Unknown",
            project_type=dict(self._fields['project_type'].selection).get(self.project_type, '').title(),
        )

        self._send_custom_notification(pm_group.users, title, message)
        
    def _send_custom_notification(self, user_ids, title, message):
        """Send custom bell notification to specific users"""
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

    @api.depends_context('uid')
    def _compute_is_pm_manager(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_software_manager', raise_if_not_found=False)
        for rec in self:
            rec.is_pm_manager = group and self.env.user in group.users

    @api.depends_context('uid')
    def _compute_is_scrum_master(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_software_scrum_master', raise_if_not_found=False)
        for rec in self:
            rec.is_scrum_master = group and self.env.user in group.users

    @api.depends_context('uid')
    def _compute_is_developer(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_software_developer', raise_if_not_found=False)
        for rec in self:
            rec.is_developer = group and self.env.user in group.users

    @api.depends('stage_id.name', 'project_type', 'scrum_master_id', 'developer_id')
    def _compute_action_visibility(self):
        for rec in self:
            is_draft = rec.stage_id.name == 'Draft'
            is_in_progress = rec.stage_id.name == 'In Progress'
            
            # Only PM can assign Scrum Master (in Draft or In Progress, in-house, no Scrum yet)
            rec.can_assign_scrum = (
                rec.is_pm_manager and 
                rec.project_type == 'in_house' and 
                not rec.scrum_master_id and
                (is_draft or is_in_progress)
            )
            
            # ONLY Scrum Master can assign Developer (not PM!)
            # Requires: in-house, has Scrum Master, no Developer yet, in In Progress
            rec.can_assign_dev = (
                rec.is_scrum_master and                    # Only Scrum Master
                rec.project_type == 'in_house' and
                rec.scrum_master_id and                    # A Scrum Master must be assigned
                not rec.developer_id and
                is_in_progress
            )
    @api.depends('stage_id.name', 'developer_id', 'issue_fixed')
    def _compute_issue_fixed_software_visible(self):
        developer_group = self.env.ref('odoo_website_helpdesk.helpdesk_software_developer', raise_if_not_found=False)
        is_developer = developer_group and self.env.user in developer_group.users

        for ticket in self:
            not_draft = ticket.stage_id and ticket.stage_id.name != 'Draft'
            in_progress = ticket.stage_id and ticket.stage_id.name == 'In Progress'
            not_already_resolved = ticket.issue_fixed != 'yes'

            ticket.issue_fixed_software_visible = (
                is_developer and
                not_draft and
                in_progress and
                not_already_resolved
            )
    
    def toggle_issue_fixed_software(self):
        """Toggle called from Kanban card – only developers can use it"""
        self.ensure_one()

        developer_group = self.env.ref('odoo_website_helpdesk.helpdesk_software_developer')
        if not (developer_group and self.env.user in developer_group.users):
            raise ValidationError(_("Only Developers can mark a ticket as resolved."))

        done_stage = self.env.ref('odoo_website_helpdesk.stage_done', raise_if_not_found=False)
        if not done_stage:
            # Fallback to any closing stage
            done_stage = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)

        if self.issue_fixed == 'yes':
            # Allow toggling back (optional – remove if you don't want this)
            self.write({'issue_fixed': 'no', 'stage_id': self.env.ref('odoo_website_helpdesk.stage_progress').id})
        else:
            self.write({
                'issue_fixed': 'yes',
                'stage_id': done_stage.id if done_stage else False,
            })

        # Reuse existing notification logic
        self._send_resolution_notification()
    
    @api.depends()  # No dependencies needed
    def _compute_software_project(self):
        project = self.env['project.project'].search([('name', '=', 'Software Support')], limit=1)
        if not project:
            # Create it automatically if doesn't exist
            project = self.env['project.project'].create({
                'name': 'Software Support',
                'privacy_visibility': 'employees',  
                'allow_timesheets': True, 
            })
        for rec in self:
            rec.software_project_id = project.id
        
    @api.depends('developer_id', 'stage_id.name')
    def _compute_assigned_badge_visible(self):
        for rec in self:
            rec.assigned_badge_visible = bool(rec.developer_id) or bool(rec.scrum_master_id)

    def action_assign_scrum_wizard(self):
        self.ensure_one()
        return {
            'name': _('Assign Scrum Master'),
            'type': 'ir.actions.act_window',
            'res_model': 'software.assign.scrum.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id}
        }

    def action_assign_developer_wizard(self):
        self.ensure_one()
        return {
            'name': _('Assign Developer'),
            'type': 'ir.actions.act_window',
            'res_model': 'software.assign.developer.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id}
        }

    def _create_task_for_developer(self, developer_id):
        # Use the dedicated software project
        project = self.software_project_id
        
        # Fallback safety (should never happen now)
        if not project:
            raise ValidationError(_("Software Support project not found and could not be created. Contact administrator."))

        vals = {
            'name': f"Fix: {self.name} - {self.subject or 'Software Issue'}",
            'project_id': project.id,
            'user_ids': [(6, 0, [developer_id])],  # Clear and set only this developer
            'description': self.description or '',
            'partner_id': self.customer_id.id if self.customer_id else False,
            'ticket_id': self.id,  # Back-link
        }
        task = self.env['project.task'].create(vals)
        self.write({'project_task_id': task.id})
        return task

    def action_mark_resolved(self):
        # Developer Action
        self.ensure_one()
        resolved_stage = self.env.ref('odoo_website_helpdesk.stage_done', raise_if_not_found=False)
        self.write({'stage_id': resolved_stage.id, 'issue_fixed': 'yes'})
        self._send_resolution_notification()

    def action_reply_to_ticket(self):
        """Open composer to reply by email to the customer (for outsourced tickets)"""
        self.ensure_one()
        
        if not self.email or not self.customer_id:
            raise ValidationError(_("Cannot send email: customer email is missing."))
        
        # Build context with defaults 
        composer_context = {
            'default_model': self._name,               # 'ticket.helpdesk.software'
            'default_res_ids': [self.id],               # Link to current ticket
            'default_composition_mode': 'comment', 
            'default_partner_ids': [(4, self.customer_id.id)],  # Pre-add customer as recipient
            'default_subject': f"Re: {self.name} - {self.subject or ''}",
            'default_email_from': self.env.user.email or self.env.company.email,
            'mark_so_as_sent': True, 
        }
        
        return {
            'name': _('Reply to Ticket'),
            'type': 'ir.actions.act_window',
            'res_model': 'mail.compose.message',
            'view_mode': 'form',
            'target': 'new',
            'context': composer_context,
        }
    @api.depends('project_type', 'stage_id.name')
    def _compute_can_reply_outsourced(self):
        pm_group = self.env.ref('odoo_website_helpdesk.helpdesk_software_manager', raise_if_not_found=False)
        is_pm = pm_group and self.env.user in pm_group.users
        
        for rec in self:
            rec.can_reply_outsourced = (
                is_pm and
                rec.project_type == 'outsourced' and
                rec.stage_id and rec.stage_id.name not in ('Done', 'Closed', 'Cancelled')
            )
    
    @api.depends('message_ids.author_id', 'message_ids.subtype_id', 'project_type')
    def _compute_has_pm_reply(self):
        # Get PM group users
        pm_group = self.env.ref('odoo_website_helpdesk.helpdesk_software_manager', raise_if_not_found=False)
        if not pm_group:
            for rec in self:
                rec.has_pm_reply = False
            return

        pm_user_ids = pm_group.users.ids

        # Fetch messages that are comments (not system notes) from PMs
        for ticket in self:
            if ticket.project_type != 'outsourced':
                ticket.has_pm_reply = False
                continue

            has_reply = ticket.message_ids.filtered(
                lambda m: m.author_id
                and m.author_id.id in pm_user_ids
                and m.subtype_id == self.env.ref('mail.mt_comment')
            )
            ticket.has_pm_reply = bool(has_reply)
    
    
    def _send_resolution_notification(self):
        # Notify Scrum Master and PM
        users_to_notify = self.env['res.users']
        if self.scrum_master_id:
            users_to_notify |= self.scrum_master_id
        
        # Add PM Managers
        pm_group = self.env.ref('odoo_website_helpdesk.helpdesk_software_manager')
        if pm_group:
            users_to_notify |= pm_group.users

        for user in users_to_notify:
             self.env['custom.notification'].sudo().create({
                'title': _("Software Ticket Resolved"),
                'message': _("Ticket %s has been resolved by %s.") % (self.name, self.env.user.name),
                'user_id': user.id,
                'action_model': self._name,
                'action_res_id': self.id,
            })
    
    def _send_scrum_assignment_notification(self, old_scrum_id=None):
        """Notify when Scrum Master is assigned"""
        new_scrum = self.scrum_master_id
        if not new_scrum:
            return

        title = _("Software Ticket: Assigned as Scrum Master")
        message = _(
            "You have been assigned as Scrum Master for ticket {ticket_name}.\n"
            "Subject: {subject}\n"
            "Project Type: {project_type}\n"
            "Assigned by: {assigner}"
        ).format(
            ticket_name=self.name,
            subject=self.subject or "No subject",
            project_type=dict(self._fields['project_type'].selection).get(self.project_type, '').title(),
            assigner=self.env.user.name,
        )

        self._send_custom_notification([new_scrum], title, message)

        # Optional: notify previous Scrum Master if reassigned
        if old_scrum_id and old_scrum_id != new_scrum.id:
            old_scrum = self.env['res.users'].browse(old_scrum_id)
            if old_scrum.exists():
                title_old = _("Software Ticket: Aassigned")
                message_old = _(
                    "Ticket {ticket_name} has been assigned.\n"
                    "You are no longer the Scrum Master. New Scrum Master: {new_scrum}"
                ).format(
                    ticket_name=self.name,
                    new_scrum=new_scrum.name,
                )
                self._send_custom_notification([old_scrum], title_old, message_old)
    
    def _send_developer_assignment_notification(self, old_dev_id=None):
        """Notify when Developer is assigned"""
        new_dev = self.developer_id
        if not new_dev:
            return

        title = _("Software Ticket: Assigned to You as Developer")
        message = _(
            "You have been assigned to resolve ticket {ticket_name}.\n"
            "Subject: {subject}\n"
            "Project Type: {project_type}\n"
            "Scrum Master: {scrum}\n"
            "Assigned by: {assigner}"
        ).format(
            ticket_name=self.name,
            subject=self.subject or "No subject",
            project_type=dict(self._fields['project_type'].selection).get(self.project_type, '').title(),
            scrum=self.scrum_master_id.name if self.scrum_master_id else "Not assigned",
            assigner=self.env.user.name,
        )

        self._send_custom_notification([new_dev], title, message)

        # Optional: notify previous developer
        if old_dev_id and old_dev_id != new_dev.id:
            old_dev = self.env['res.users'].browse(old_dev_id)
            if old_dev.exists():
                title_old = _("Software Ticket: Assigned")
                message_old = _(
                    "Ticket {ticket_name} has been assigned.\n"
                    "You are no longer the assigned developer. New developer: {new_dev}"
                ).format(
                    ticket_name=self.name,
                    new_dev=new_dev.name,
                )
                self._send_custom_notification([old_dev], title_old, message_old)
    
    def write(self, vals):
        # Track old values before write
        old_scrum = {ticket.id: ticket.scrum_master_id.id for ticket in self}
        old_dev = {ticket.id: ticket.developer_id.id for ticket in self}

        result = super(TicketHelpdeskSoftware, self).write(vals)

        # Send notifications only if fields changed
        if 'scrum_master_id' in vals:
            for ticket in self:
                old_id = old_scrum.get(ticket.id)
                if (old_id or False) != (ticket.scrum_master_id.id or False):
                    ticket._send_scrum_assignment_notification(old_id)

        if 'developer_id' in vals:
            for ticket in self:
                old_id = old_dev.get(ticket.id)
                if (old_id or False) != (ticket.developer_id.id or False):
                    ticket._send_developer_assignment_notification(old_id)

        return result
    @api.model
    def get_software_portal_dashboard_data(self, filter_project_type=None):
        domain = []
        user = self.env.user
        
        # Determine dashboard mode
        if user.has_group('odoo_website_helpdesk.helpdesk_software_manager'):
            dashboard_mode = 'manager'
        elif user.has_group('odoo_website_helpdesk.helpdesk_software_scrum_master'):
            dashboard_mode = 'scrum_master'
            domain = [('scrum_master_id', '=', user.id)]
        elif user.has_group('odoo_website_helpdesk.helpdesk_software_developer'):
            dashboard_mode = 'developer'
            domain = [('developer_id', '=', user.id)]
        else:
            # Fallback: no access
            return {
                'total': 0, 'in_progress': 0, 'resolved': 0,
                'dashboard_mode': 'portal',
                'current_filter': 'all',
                'by_stage': {'labels': [], 'datasets': []},
                'by_project_type': {'labels': [], 'datasets': []},
                'by_severity': {'labels': ['Low', 'Medium', 'High'], 'datasets': [{'data': [0, 0, 0], 'label': 'Tickets'}]},
            }

        # CRITICAL FIX: Force in-house only for Scrum Master and Developer
        if dashboard_mode in ('scrum_master', 'developer'):
            domain += [('project_type', '=', 'in_house')]

        # Apply project type filter only for Manager
        if dashboard_mode == 'manager' and filter_project_type and filter_project_type != 'all':
            domain.append(('project_type', '=', filter_project_type))

        tickets = self.search(domain)
        
        total_tickets = len(tickets)
        in_progress = len(tickets.filtered(lambda t: t.stage_id.name == 'In Progress'))
        resolved = len(tickets.filtered(lambda t: t.stage_id.name in ('Done', 'Closed')))

        # By Stage
        by_stage = {}
        for t in tickets:
            stage = t.stage_id.name or 'No Stage'
            by_stage[stage] = by_stage.get(stage, 0) + 1

        # By Project Type (only relevant for Manager)
        by_project_type = {}
        for t in tickets:
            p_type = dict(self._fields['project_type'].selection).get(t.project_type, 'Unknown')
            by_project_type[p_type] = by_project_type.get(p_type, 0) + 1

        # By Severity
        by_severity = {'Low': 0, 'Medium': 0, 'High': 0}
        for t in tickets:
            sev = t.severity or 'normal'
            if sev == 'low':
                by_severity['Low'] += 1
            elif sev == 'high':
                by_severity['High'] += 1
            else:
                by_severity['Medium'] += 1

        return {
            'total': total_tickets,
            'in_progress': in_progress,
            'resolved': resolved,
            
            'dashboard_mode': dashboard_mode,
            'current_filter': filter_project_type or 'all',
            
            'by_stage': {
                'labels': list(by_stage.keys()),
                'datasets': [{'data': list(by_stage.values()), 'label': 'Tickets'}]
            },
            'by_project_type': {
                'labels': list(by_project_type.keys()),
                'datasets': [{'data': list(by_project_type.values()), 'label': 'Tickets'}]
            },
            'by_severity': {
                'labels': ['Low', 'Medium', 'High'],
                'datasets': [{'data': [by_severity['Low'], by_severity['Medium'], by_severity['High']], 'label': 'Tickets by Severity'}]
            },
        }

    @api.model
    def action_print_dashboard_report(self, period, date_from=None, date_to=None, stage_id=False):
        domain = []
        if period == 'custom':
            domain += [('create_date', '>=', date_from), ('create_date', '<=', date_to + ' 23:59:59')]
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
            'report_name': 'odoo_website_helpdesk.report_ticket_helpdesk_software_template',
            'model': 'ticket.helpdesk.software',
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

class SoftwareAssignScrumWizard(models.TransientModel):
    _name = 'software.assign.scrum.wizard'
    _description = 'Assign Scrum Master'

    ticket_id = fields.Many2one('ticket.helpdesk.software', required=True)
    scrum_master_id = fields.Many2one(
        'res.users',
        string='Scrum Master',
        required=True,
        domain=lambda self: [('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_software_scrum_master').id)]
    )
    reason = fields.Text(string='Reason')

    def action_assign(self):
        self.ensure_one()
        ticket = self.ticket_id

        ticket.write({
            'scrum_master_id': self.scrum_master_id.id,
            'reason': self.reason,
        })

        # Move to In Progress if still in Draft
        in_progress = self.env.ref('odoo_website_helpdesk.stage_progress', raise_if_not_found=False)
        if in_progress and ticket.stage_id.name == 'Draft':
            ticket.stage_id = in_progress.id

        return {'type': 'ir.actions.act_window_close'}


class SoftwareAssignDeveloperWizard(models.TransientModel):
    _name = 'software.assign.developer.wizard'
    _description = 'Assign Developer'

    ticket_id = fields.Many2one('ticket.helpdesk.software', required=True)
    developer_id = fields.Many2one(
        'res.users',
        string='Developer',
        required=True,
        domain=lambda self: [('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_software_developer').id)]
    )
    reason = fields.Text(string='Reason')

    def action_assign(self):
        self.ensure_one()
        ticket = self.ticket_id

        # Optional: Remove old task if exists
        if ticket.project_task_id:
            ticket.project_task_id.unlink()

        ticket.write({
            'developer_id': self.developer_id.id,
            'assigned_user_id': self.developer_id.id,
            'reason': self.reason,
        })

        # Create task for the developer
        ticket._create_task_for_developer(self.developer_id.id)

        return {'type': 'ir.actions.act_window_close'}
    

class ProjectTask(models.Model):
    _inherit = 'project.task'

    ticket_id = fields.Many2one(
        'ticket.helpdesk.software',
        string='Software Support Ticket',
        ondelete='cascade',  # CRITICAL: CASCADE deletes task when ticket deleted
        readonly=True,
        index=True
    )