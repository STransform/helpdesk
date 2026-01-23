from odoo import api, fields, models, _, registry, SUPERUSER_ID
from odoo.exceptions import ValidationError
from datetime import datetime, timedelta
import xmlrpc.client
import logging
import threading
import time

_logger = logging.getLogger(__name__)

class TicketHelpdeskSoftware(models.Model):
    _name = 'ticket.helpdesk.software'
    _description = 'Software Support Ticket'
    _inherit = ['ticket.helpdesk', 'mail.thread', 'mail.activity.mixin']
    
    # Software Specific Fields
    company_name = fields.Char(string='Company Name')
    project_type = fields.Selection([
        ('in_house', 'In-House Project'),
        ('outsourced', 'Outsourced Project')
    ], string='Project Type', default='in_house')
    project_module_names = fields.Char(string='Project / Module Names')
    stage_id_name = fields.Char(related='stage_id.name', string='Stage Name', readonly=True)
   
    # New Workflow Fields
    assignment_type = fields.Selection([
        ('none', 'Not Assigned'),
        ('support_team', 'Support Team'),
        ('subcontractor', 'Subcontractor')
    ], string='Assignment Type', default='none', tracking=True)
   
    escalation_level = fields.Selection([
        ('none', 'Not Escalated'),
        ('change_management', 'Change Management'),
        ('ceo', 'CEO')
    ], string='Escalation Level', default='none', tracking=True)
   
    escalation_reason = fields.Text(string='Escalation Reason')
    assignment_reason = fields.Text(string='Assignment Reason')
   
    # Assignment Fields
    assigned_to_support_id = fields.Many2one('res.users', string='Assigned to Support Team', tracking=True)
    assigned_to_subcontractor_id = fields.Many2one('res.users', string='Assigned to Subcontractor', tracking=True)
    escalated_to_cm_id = fields.Many2one('res.users', string='Escalated to Change Management', tracking=True)
    escalated_to_ceo_id = fields.Many2one('res.users', string='Escalated to CEO', tracking=True)
    quantity = fields.Integer(string='Quantity', required=False, default=1)
    # External Integration Fields
    external_task_id = fields.Integer(string='External Task ID', readonly=True, copy=False)
    project_task_id = fields.Many2one('project.task', string='Local Task (Deprecated)', ondelete='set null', readonly=True)
    formally_assigned = fields.Boolean(
        string="Manually Assigned",
        default=False,
        help="True when ticket was manually assigned via Assign button (not auto-assigned)",
        tracking=True,
    )
    # Visibility / Access Flags - New Workflow
    is_support_team = fields.Boolean(compute='_compute_user_groups')
    is_subcontractor = fields.Boolean(compute='_compute_user_groups')
    is_change_management = fields.Boolean(compute='_compute_user_groups')
    is_ceo = fields.Boolean(compute='_compute_user_groups')
    # Button Visibility
    can_assign = fields.Boolean(compute='_compute_button_visibility')
    can_escalate_cm = fields.Boolean(compute='_compute_button_visibility')
    can_escalate_ceo = fields.Boolean(compute='_compute_button_visibility')
    can_resolve = fields.Boolean(compute='_compute_button_visibility')
   
    assigned_badge_visible = fields.Boolean(compute='_compute_assigned_badge_visible')
    escalation_badge_visible = fields.Boolean(
        compute='_compute_escalation_badge_visible',
        store=False
    )
   
   
    @api.model
    def create(self, vals):
        # Set In Progress stage if not provided
        if 'stage_id' not in vals:
            in_progress_stage = self.env.ref('odoo_website_helpdesk.stage_in_progress', raise_if_not_found=False)
            if in_progress_stage:
                vals['stage_id'] = in_progress_stage.id
        # Generate sequence
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('ticket.helpdesk.software') or _('New')
        # Create the ticket
        ticket = super(TicketHelpdeskSoftware, self).create(vals)
        # Auto-assign to Support Team
        support_group = self.env.ref('odoo_website_helpdesk.helpdesk_support_team', raise_if_not_found=False)
        if support_group and support_group.users and not ticket.assigned_user_id:
            support_user = support_group.users[0] # Round-robin later
            ticket.with_context(auto_assign_on_create=True).write({
                'assigned_user_id': support_user.id,
                'assigned_to_support_id': support_user.id,
                'assignment_type': 'support_team',
                'assignment_reason': 'Auto-assigned on ticket creation',
            })
            # Send assignment notification
            ticket._send_assignment_notification(support_user, 'support_team')
            # Create associated project task
            ticket._create_or_update_project_task()
        return ticket

    def _get_external_credentials(self):
        """Retrieve external connection details from settings"""
        ICP = self.env['ir.config_parameter'].sudo()
        url = ICP.get_param('odoo_website_helpdesk.external_project_url')
        db = ICP.get_param('odoo_website_helpdesk.external_project_db')
        username = ICP.get_param('odoo_website_helpdesk.external_project_user')
        password = ICP.get_param('odoo_website_helpdesk.external_project_password')
        return url, db, username, password

    def _ensure_external_user(self, models, db, uid, password, local_user):
        """
        Find external user by login. If not found, create them.
        Ensures they have 'Internal User' and 'Project User' groups remote.
        """
        if not local_user or not local_user.login:
             return False

        email = local_user.login
        try:
            # 1. Search
            ext_user_ids = models.execute_kw(db, uid, password, 'res.users', 'search', [[['login', '=', email]]])
            if ext_user_ids:
                return ext_user_ids[0]
            
            # 2. Create if missing
            _logger.info(f"External user not found for {email}. Creating...")
            
            # Find Group IDs on remote system (Internal & Project)
            # We use ir.model.data to be safe about XML IDs
            # 'base.group_user' = Internal User
            # 'project.group_project_user' = Project User
            
            groups_to_add = []
            
            # Helper to find group ID by xml_id
            def get_group_id(xml_id):
                module, name = xml_id.split('.')
                res = models.execute_kw(db, uid, password, 'ir.model.data', 'search_read', 
                                      [[['module', '=', module], ['name', '=', name]]], 
                                      {'fields': ['res_id'], 'limit': 1})
                return res[0]['res_id'] if res else False

            internal_group_id = get_group_id('base.group_user')
            project_group_id = get_group_id('project.group_project_user')
            
            if internal_group_id:
                groups_to_add.append(internal_group_id)
            if project_group_id:
                groups_to_add.append(project_group_id)
                
            user_vals = {
                'name': local_user.name,
                'login': email,
                'email': email,
                'password': 'password123', # Set a default password or generate random
                'groups_id': [(6, 0, groups_to_add)] if groups_to_add else [],
                'company_id': 1, # Default company, risky if multi-company
            }
            
            new_user_id = models.execute_kw(db, uid, password, 'res.users', 'create', [user_vals])
            _logger.info(f"Created external user {email} (ID: {new_user_id})")
            return new_user_id

        except Exception as e:
            _logger.error("Failed to ensure external user: %s", str(e))
            return False

            
    def _create_or_update_project_task(self):
        """
        Trigger asynchronous task synchronization.
        Spawns a thread to handle the external XML-RPC call to avoid UI blocking.
        """
        self.ensure_one()
        
        # Gather data needed for the thread
        # We pass simple data types, not recordsets, to be thread-safe
        data = {
            'ticket_id': self.id,
            'subject': self.subject or self.name,
            'description': self.description or '',
            'issue_fixed': self.issue_fixed,
            'assignment_type': self.assignment_type,
            'assigned_user_id': self.assigned_user_id.id,
            'assigned_user_name': self.assigned_user_id.name,
            'assigned_user_login': self.assigned_user_id.login,
            'external_task_id': self.external_task_id,
            'db_name': self.env.cr.dbname,  # Current DB name for new cursor
        }

        # Spawn Thread
        thread = threading.Thread(target=self._sync_external_task_worker, args=(data,))
        thread.start()

    def _sync_external_task_worker(self, data):
        """
        Worker method running in a separate thread.
        Establishes its own cursor and environment.
        """
        # Create new cursor
        db_registry = registry(data['db_name'])
        with db_registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            # We don't browse the ticket immediately to avoid "Record not found" if transaction is slow
            # But eventually we need to write back.
            
            try:
                # 1. Get Credentials (from System Parameters, available in new env)
                # Note: We need to instantiate the model to call the method or just call via env
                ICP = env['ir.config_parameter'].sudo()
                url = ICP.get_param('odoo_website_helpdesk.external_project_url')
                db = ICP.get_param('odoo_website_helpdesk.external_project_db')
                username = ICP.get_param('odoo_website_helpdesk.external_project_user')
                password = ICP.get_param('odoo_website_helpdesk.external_project_password')
                
                if not all([url, db, username, password]):
                    _logger.warning("External Project Integration not configured. Worker stopping.")
                    return

                # 2. Authenticate
                common = xmlrpc.client.ServerProxy('{}/xmlrpc/2/common'.format(url))
                uid = common.authenticate(db, username, password, {})
                if not uid:
                    _logger.error("External Authentication Failed in Worker.")
                    return 

                models = xmlrpc.client.ServerProxy('{}/xmlrpc/2/object'.format(url))

                # 3. Resolve Project
                project_name = 'Software Support'
                project_ids = models.execute_kw(db, uid, password, 'project.project', 'search', [[['name', '=', project_name]]])
                if project_ids:
                    project_id = project_ids[0]
                else:
                    project_id = models.execute_kw(db, uid, password, 'project.project', 'create', [{'name': project_name}])

                # 4. Resolve Assignee
                assignee_ids = []
                if data.get('assigned_user_id') and data.get('assigned_user_login'):
                    # Reuse the _ensure_external_user logic. 
                    # Use a temporary instance of the model to access the method
                    TicketModel = env['ticket.helpdesk.software']
                    
                    # We need to construct a 'dummy' local user object or modify _ensure_external_user to take dict
                    # Easier: Modify _ensure_external_user to accept data dict or just replicate logic here.
                    # Let's call the method but we need to pass a recordset mock or fetch the record.
                    # Fetching the record assumes it's committed.
                    
                    # Retry fetching the user if not found immediately (race condition safety)
                    local_user = env['res.users'].browse(data['assigned_user_id'])
                    if local_user.exists():
                         ext_user_id = TicketModel._ensure_external_user(models, db, uid, password, local_user)
                         if ext_user_id:
                             assignee_ids = [ext_user_id]
                    else:
                         _logger.warning(f"Local user {data['assigned_user_id']} not found in worker thread.")

                # 5. Resolve Stage
                target_stage_name = 'Done' if data.get('issue_fixed') == 'yes' else 'In Progress'
                stage_ids = models.execute_kw(db, uid, password, 'project.task.type', 'search', [[['name', '=', target_stage_name], ['project_ids', 'in', [project_id]]]])
                stage_id = stage_ids[0] if stage_ids else False
                
                # 6. Prepare Values
                task_vals = {
                    'name': data['subject'],
                    'project_id': project_id,
                    'description': data['description'],
                }
                if assignee_ids:
                     task_vals['user_ids'] = [(6, 0, assignee_ids)]
                
                if stage_id:
                    task_vals['stage_id'] = stage_id

                # 7. Create or Update
                new_task_id = False
                if data.get('external_task_id'):
                    # Update existing
                     models.execute_kw(db, uid, password, 'project.task', 'write', [[data['external_task_id']], task_vals])
                else:
                    # Create new
                    new_task_id = models.execute_kw(db, uid, password, 'project.task', 'create', [task_vals])
                
                # 8. Write back to local ticket if new ID created
                if new_task_id:
                    # Retry loop to find the ticket (wait for main transaction commit)
                    Ticket = env['ticket.helpdesk.software']
                    ticket = Ticket.browse(data['ticket_id'])
                    
                    found = False
                    for i in range(5): # Try 5 times
                        if ticket.exists():
                            found = True
                            break
                        time.sleep(1) # Wait 1 second
                        # Invalidate cache to see new record? 
                        # New cursor should see committed data automatically after start, 
                        # but if we browsed earlier it might be cached? 
                        # Safest to browse inside loop or just rely on new cursor read.
                        ticket = Ticket.browse(data['ticket_id'])
                    
                    if found:
                        ticket.write({'external_task_id': new_task_id})
                        # Explicit commit for the thread's cursor
                        cr.commit()
                        _logger.info(f"External Task {new_task_id} linked to Ticket {data['ticket_id']}")
                    else:
                        _logger.error(f"Ticket {data['ticket_id']} not found to link external task (Timeout).")

            except Exception as e:
                _logger.error("Error in External Task Worker: %s", str(e))
                # Rollback thread cursor if error
                cr.rollback()

    @api.depends('stage_id.name', 'formally_assigned', 'assignment_type', 'escalation_level', 'assigned_user_id')
    def _compute_assigned_badge_visible(self):
        for ticket in self:
            in_progress = ticket.stage_id and ticket.stage_id.name == 'In Progress'
            manually_assigned = ticket.formally_assigned
            has_assignment = ticket.assignment_type != 'none'
            not_escalated = ticket.escalation_level == 'none'
            has_assignee = bool(ticket.assigned_user_id)
            ticket.assigned_badge_visible = (
                in_progress
                and manually_assigned
                and has_assignment
                and not_escalated
                and has_assignee
            )
    @api.depends('escalation_level', 'stage_id')
    def _compute_escalation_badge_visible(self):
        for ticket in self:
            in_progress = ticket.stage_id and ticket.stage_id.name == 'In Progress'
            is_escalated = ticket.escalation_level in ('change_management', 'ceo')
            ticket.escalation_badge_visible = in_progress and is_escalated
    def _send_support_team_notification(self):
        """Notify all Support Team members when a new ticket is created"""
        support_group = self.env.ref('odoo_website_helpdesk.helpdesk_support_team', raise_if_not_found=False)
        if not support_group or not support_group.users:
            return
        title = _("New Software Support Ticket Created")
        message = _(
            "A new software support ticket has been submitted.\n"
            "Ticket: {ticket_name}\n"
            "Subject: {subject}\n"
            "Customer: {customer}\n"
            "Project Type: {project_type}\n\n"
            "Please review and take action."
        ).format(
            ticket_name=self.name,
            subject=self.subject or "No subject",
            customer=self.customer_name or "Unknown",
        )
        self._send_custom_notification(support_group.users, title, message)
    def _send_custom_notification(self, recipients, title, message):
        """
        Send custom notification - flexible input:
        - res.users recordset
        - single res.users record
        - list/set/tuple of user IDs
        - single integer ID
        """
        self.ensure_one()
        
        if not recipients:
            return

        # Normalize to list of IDs
        if isinstance(recipients, models.BaseModel):
            if recipients._name != 'res.users':
                # If someone passed a group by mistake
                recipients = recipients.users
            user_ids = recipients.ids
        elif isinstance(recipients, (int, float)):
            user_ids = [int(recipients)]
        elif isinstance(recipients, (list, tuple, set)):
            # Assume it's IDs or try to extract .ids if records
            if recipients and isinstance(recipients[0], models.BaseModel):
                user_ids = [r.id for r in recipients if r]
            else:
                user_ids = [int(x) for x in recipients if x]
        else:
            raise TypeError("Unsupported recipients type for notification")

        if not user_ids:
            return

        # Create notifications
        Notification = self.env['custom.notification'].sudo()
        for uid in user_ids:
            Notification.create({
                'title': title,
                'message': message,
                'user_id': uid,
                'action_model': self._name,
                'action_res_id': self.id,
        })
    @api.depends_context('uid')
    def _compute_user_groups(self):
        """Unified method to compute all user group memberships"""
        support_group = self.env.ref('odoo_website_helpdesk.helpdesk_support_team', raise_if_not_found=False)
        subcontractor_group = self.env.ref('odoo_website_helpdesk.helpdesk_subcontractor', raise_if_not_found=False)
        cm_group = self.env.ref('odoo_website_helpdesk.helpdesk_change_management', raise_if_not_found=False)
        ceo_group = self.env.ref('odoo_website_helpdesk.helpdesk_ceo', raise_if_not_found=False)
        for rec in self:
            rec.is_support_team = support_group and self.env.user in support_group.users
            rec.is_subcontractor = subcontractor_group and self.env.user in subcontractor_group.users
            rec.is_change_management = cm_group and self.env.user in cm_group.users
            rec.is_ceo = ceo_group and self.env.user in ceo_group.users
    @api.depends('stage_id.name', 'formally_assigned', 'escalation_level', 'is_support_team', 'assignment_type')
    def _compute_button_visibility(self):
        for rec in self:
            is_in_progress = rec.stage_id and rec.stage_id.name == 'In Progress'
            not_escalated = rec.escalation_level == 'none'
            is_manually_assigned = rec.formally_assigned
            # Assign button visible ONLY when:
            # - User is Support Team
            # - Stage is In Progress
            # - NOT manually assigned yet (auto-assigned is allowed to be re-assigned)
            # - Not escalated
            rec.can_assign = (
                rec.is_support_team
                and is_in_progress
                and not is_manually_assigned # ← key condition
                and not_escalated
            )
            # Escalate to CM → after any assignment (manual or auto)
            rec.can_escalate_cm = (
                rec.is_support_team
                and is_in_progress
                and rec.assignment_type != 'none' # must have someone assigned
                and not_escalated
            )
            # === Escalate to CEO: Visible to Change Management when escalated to them ===
            rec.can_escalate_ceo = (
                rec.is_change_management and
                is_in_progress and
                rec.escalation_level == 'change_management'
            )
            # === Resolve Button: Visible to whoever it's currently assigned/escalated to ===
            rec.can_resolve = (
                rec.issue_fixed != 'yes' and
                (
                    (rec.assignment_type == 'support_team' and rec.assigned_to_support_id and rec.assigned_to_support_id.id == self.env.user.id) or
                    (rec.assignment_type == 'subcontractor' and rec.assigned_to_subcontractor_id and rec.assigned_to_subcontractor_id.id == self.env.user.id) or
                    (rec.escalation_level == 'change_management' and rec.escalated_to_cm_id and rec.escalated_to_cm_id.id == self.env.user.id) or
                    (rec.escalation_level == 'ceo' and rec.escalated_to_ceo_id and rec.escalated_to_ceo_id.id == self.env.user.id)
                )
            )
   
   
    def action_open_assign_wizard(self):
        """Open generic assign wizard with Support Team / Subcontractor options"""
        self.ensure_one()
        return {
            'name': _('Assign Ticket'),
            'type': 'ir.actions.act_window',
            'res_model': 'software.assign.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id}
        }
   
    def action_open_escalate_cm_wizard(self):
        """Open escalate to Change Management wizard"""
        self.ensure_one()
        return {
            'name': _('Escalate to Change Management'),
            'type': 'ir.actions.act_window',
            'res_model': 'software.escalate.cm.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id}
        }
   
    def action_open_escalate_ceo_wizard(self):
        """Open escalate to CEO wizard"""
        self.ensure_one()
        return {
            'name': _('Escalate to CEO'),
            'type': 'ir.actions.act_window',
            'res_model': 'software.escalate.ceo.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id}
        }
   
    def _send_assignment_notification(self, assigned_user, assignment_type):
        self.ensure_one()
        if not assigned_user:
            return
        title = _("Software Ticket: Assigned to You")
        message = _(
            "You have been assigned a software support ticket.\n"
            "Ticket: {ticket}\n"
            "Subject: {subject}\n"
            "Assigned by: {by}"
        ).format(
            ticket=self.name,
            subject=self.subject or _("No subject"),
            by=self.env.user.name,
        )
        self._send_custom_notification(assigned_user, title, message)
   
    def _send_escalation_notification(self, escalated_user, escalation_level):
        """Send notification when ticket is escalated"""
        self.ensure_one()
        if not escalated_user:
            return
        title = _("Software Ticket Escalated")
        message = _(
            "Ticket **{ticket}** has been escalated to you.\n\n"
            "Subject: {subject}\n"
            "Escalated by: {by}\n"
            "Reason: {reason}"
        ).format(
            ticket=self.name,
            subject=self.subject or _("No subject"),
            by=self.env.user.name,
            reason=self.escalation_reason or _("Not provided")
        )
        self._send_custom_notification(escalated_user, title, message)
    def action_mark_resolved(self):
        self.ensure_one()
        resolved_stage = self.env.ref('odoo_website_helpdesk.stage_done', raise_if_not_found=False)
        
        write_vals = {
            'stage_id': resolved_stage.id,
            'issue_fixed': 'yes'
        }
        
        self.write(write_vals)
        self._send_resolution_notification()
        
        # Update task stage to Done — but KEEP the current assignee!
        if self.project_task_id:
            done_stage = self.project_task_id.project_id.type_ids.filtered(lambda s: s.name == 'Done')
            task_write = {}
            if done_stage:
                task_write['stage_id'] = done_stage[0].id
            # IMPORTANT: Do NOT remove the assignee here!
            # task_write['user_ids'] = [(5, 0, 0)]  ← REMOVE or COMMENT this line
            if task_write:
                self.project_task_id.write(task_write)
   
    def _send_resolution_notification(self):
        users_to_notify = self.env['res.users']
        # PM / Software Manager group
        pm_group = self.env.ref('odoo_website_helpdesk.helpdesk_support_team', raise_if_not_found=False)
        if pm_group:
            users_to_notify |= pm_group.users
        if not users_to_notify:
            return # nothing to notify
        title = _("Software Ticket Resolved")
        message = _("Ticket %s has been resolved by %s.") % (self.name, self.env.user.name)
        for user in users_to_notify:
            self.env['custom.notification'].sudo().create({
                'title': title,
                'message': message,
                'user_id': user.id,
                'action_model': self._name,
                'action_res_id': self.id,
            })
   
   
   
    def write(self, vals):
        result = super(TicketHelpdeskSoftware, self).write(vals)
        # Auto-move to Done when issue_fixed is set to 'yes' (NEW WORKFLOW)
        if 'issue_fixed' in vals and vals.get('issue_fixed') == 'yes':
            done_stage = self.env.ref('odoo_website_helpdesk.stage_done', raise_if_not_found=False)
            if done_stage:
                for ticket in self:
                    if ticket.stage_id.name != 'Done':
                        ticket.write({'stage_id': done_stage.id})
        # If assignment or escalation changes, update task
        if any(key in vals for key in ['assigned_user_id', 'assignment_type', 'escalation_level', 'escalated_to_cm_id', 'escalated_to_ceo_id']):
            for ticket in self:
                ticket._create_or_update_project_task()
        return result
   
    @api.model
    def get_software_portal_dashboard_data(self, filter_project_type='all'):
        user = self.env.user
        domain = []
        # Determine dashboard mode and base domain based on user groups
        if user.has_group('odoo_website_helpdesk.helpdesk_support_team'):
            dashboard_mode = 'manager'
            # Manager sees all tickets, with optional project_type filter
            if filter_project_type != 'all':
                domain.append(('project_type', '=', filter_project_type))
        elif user.has_group('odoo_website_helpdesk.helpdesk_change_management'):
            dashboard_mode = 'scrum_master'
            # Change Management sees only tickets escalated to them
            domain += [
                ('escalation_level', '=', 'change_management'),
                ('escalated_to_cm_id', '=', user.id)
            ]
        elif user.has_group('odoo_website_helpdesk.helpdesk_subcontractor'):
            dashboard_mode = 'developer'
            # Subcontractors see only tickets assigned to them
            domain += [
                ('assignment_type', '=', 'subcontractor'),
                ('assigned_to_subcontractor_id', '=', user.id)
            ]
        elif user.has_group('odoo_website_helpdesk.helpdesk_ceo'):
            dashboard_mode = 'ceo'
            # CEO sees escalated tickets
            domain += [
                ('escalation_level', '=', 'ceo'),
                ('escalated_to_ceo_id', '=', user.id)
            ]
        else:
            # Portal or no access
            dashboard_mode = 'portal'
            return {
                'total': 0,
                'in_progress': 0,
                'resolved': 0,
                'pending': 0, 
                'dashboard_mode': dashboard_mode,
                'current_filter': filter_project_type,
                'by_stage': {'labels': [], 'datasets': []},
                'by_project_type': {'labels': [], 'datasets': []},
                'by_severity': {'labels': [], 'datasets': []},
                'rating_average': 0.0,
                'rating_total': 0,
                'rating_distribution': {'1': 0, '2': 0, '3': 0, '4': 0, '5': 0},
                'dashboard_domain': [], 
            }
        # Search tickets with the correct domain
        tickets = self.search(domain)
        # Counts
        total_tickets = len(tickets)
        pending = len(tickets.filtered(lambda t: t.stage_id.name in ('Inbox', 'Draft'))) # ← NEW: Pending count
        in_progress = len(tickets.filtered(lambda t: t.stage_id.name == 'In Progress'))
        resolved = len(tickets.filtered(lambda t: t.stage_id.name in ('Done', 'Closed')))
        # By Stage
        stage_count = {}
        for t in tickets:
            stage_name = t.stage_id.name or 'Unknown'
           
            if stage_name in ('Inbox', 'Draft'):
                key = 'Pending'
            elif stage_name == 'In Progress':
                key = 'In Progress'
            elif stage_name in ('Done', 'Closed'):
                key = 'Resolved'
            else:
                key = stage_name # keep others as-is (Cancelled, etc.)
            stage_count[key] = stage_count.get(key, 0) + 1
        by_stage = {
            'labels': list(stage_count.keys()),
            'datasets': [{
                'label': 'Tickets',
                'data': list(stage_count.values()),
                'backgroundColor': [
                    '#adb5bd', # Pending - gray
                    '#4dabf7', # In Progress - blue
                    '#51cf66', # Resolved - green
                    '#ff6b6b', # Others - red
                ][:len(stage_count)],
            }]
        }
        # By Project Type (only relevant for manager)
        by_project_type = {'labels': [], 'datasets': [{'data': [], 'label': 'Tickets'}]}
        if dashboard_mode == 'manager':
            project_type_dict = {}
            for t in tickets:
                p_type = dict(self._fields['project_type'].selection).get(t.project_type, 'Unknown')
                project_type_dict[p_type] = project_type_dict.get(p_type, 0) + 1
            by_project_type = {
                'labels': list(project_type_dict.keys()),
                'datasets': [{'label': 'Tickets', 'data': list(project_type_dict.values())}]
            }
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
        by_severity_config = {
            'labels': ['Low', 'Medium', 'High'],
            'datasets': [{'label': 'Tickets', 'data': [by_severity['Low'], by_severity['Medium'], by_severity['High']]}]
        }
        # Rating Summary
        rating_summary = self._get_rating_summary(domain)
        return {
            'total': total_tickets,
            'pending': stage_count.get('Pending', 0), # for card
            'in_progress': stage_count.get('In Progress', 0),
            'resolved': stage_count.get('Resolved', 0),
            'dashboard_mode': dashboard_mode,
            'current_filter': filter_project_type,
            'by_stage': by_stage,
            'by_project_type': by_project_type,
            'by_severity': by_severity_config,
            'dashboard_domain': domain, # ← Critical for correct clicks
            'rating_average': rating_summary['average'],
            'rating_total': rating_summary['total_rated'],
            'rating_distribution': rating_summary['distribution'],
        }
    def _get_rating_summary(self, domain):
        """Compute rating summary for given domain using rating field"""
        tickets = self.search(domain)
       
        # Use rating field
        rated_tickets = tickets.filtered(lambda t: t.rating and t.rating != '0')
       
        total_rated = len(rated_tickets)
        if total_rated == 0:
            return {
                'average': 0.0,
                'total_rated': 0,
                'distribution': {'1': 0, '2': 0, '3': 0, '4': 0, '5': 0},
            }
       
        # Convert string ratings to int
        ratings = [int(r.rating) for r in rated_tickets]
        average = sum(ratings) / total_rated
       
        distribution = {'1': 0, '2': 0, '3': 0, '4': 0, '5': 0}
        for r in ratings:
            distribution[str(r)] += 1
       
        return {
            'average': round(average, 1),
            'total_rated': total_rated,
            'distribution': distribution,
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
class SoftwareAssignWizard(models.TransientModel):
    _name = 'software.assign.wizard'
    _description = 'Assign Software Ticket'
    ticket_id = fields.Many2one('ticket.helpdesk.software', required=True)
    assignment_type = fields.Selection([
        ('support_team', 'Assign to another Support Team'),
        ('subcontractor', 'Assign to Subcontractor Group')
    ], string='Assignment Type', required=True, default='support_team')
    user_id = fields.Many2one(
        'res.users',
        string='Assign To',
        required=True,
        domain="[('id','in',user_ids)]" # ← dynamic domain placeholder
    )
    reason = fields.Text(string='Reason', required=True)
    # Computed field for dynamic domain
    user_ids = fields.Many2many('res.users', compute='_compute_user_ids', store=False)
    @api.depends('assignment_type')
    def _compute_user_ids(self):
        """Compute the list of allowed users based on assignment_type"""
        for wizard in self:
            if wizard.assignment_type == 'support_team':
                group = self.env.ref('odoo_website_helpdesk.helpdesk_support_team', raise_if_not_found=False)
                wizard.user_ids = group.users if group else self.env['res.users']
            elif wizard.assignment_type == 'subcontractor':
                group = self.env.ref('odoo_website_helpdesk.helpdesk_subcontractor', raise_if_not_found=False)
                wizard.user_ids = group.users if group else self.env['res.users']
            else:
                wizard.user_ids = self.env['res.users']
    @api.onchange('assignment_type')
    def _onchange_assignment_type(self):
        """Optional: Force UI refresh + clear previous selection when type changes"""
        self.user_id = False # Clear previous user when type changes
        # The domain is already handled by the computed field user_ids
    def action_assign(self):
        self.ensure_one()
        if self.assignment_type == 'support_team':
            group = self.env.ref('odoo_website_helpdesk.helpdesk_support_team', raise_if_not_found=False)
            if group and self.user_id not in group.users:
                raise ValidationError("Selected user is not in Support Team group.")
        elif self.assignment_type == 'subcontractor':
            group = self.env.ref('odoo_website_helpdesk.helpdesk_subcontractor', raise_if_not_found=False)
            if group and self.user_id not in group.users:
                raise ValidationError("Selected user is not in Subcontractor group.")
        ticket = self.ticket_id.with_context(from_wizard=True)
        vals = {
            'assignment_type': self.assignment_type,
            'assignment_reason': self.reason,
            'formally_assigned': True,
        }
        if self.assignment_type == 'support_team':
            vals.update({
                'assigned_to_support_id': self.user_id.id,
                'assigned_user_id': self.user_id.id,
            })
        else: # subcontractor
            vals.update({
                'assigned_to_subcontractor_id': self.user_id.id,
                'assigned_user_id': self.user_id.id,
            })
        ticket.write(vals)
        ticket._send_assignment_notification(self.user_id, self.assignment_type)
        # Update or create project task
        ticket._create_or_update_project_task()
        return {'type': 'ir.actions.act_window_close'}
class SoftwareEscalateCMWizard(models.TransientModel):
    _name = 'software.escalate.cm.wizard'
    _description = 'Escalate to Change Management'
    ticket_id = fields.Many2one('ticket.helpdesk.software', required=True)
    cm_user_id = fields.Many2one(
        'res.users',
        string='Change Management User',
        required=True,
        domain=lambda self: [('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_change_management').id)]
    )
    reason = fields.Text(string='Escalation Reason', required=True)
   
    def action_escalate(self):
        self.ensure_one()
        ticket = self.ticket_id
       
        ticket.write({
            'escalation_level': 'change_management',
            'escalated_to_cm_id': self.cm_user_id.id,
            'escalation_reason': self.reason,
            'assigned_user_id': self.cm_user_id.id,
        })
       
        # Send notification
        ticket._send_escalation_notification(self.cm_user_id, 'change_management')
       
        # Update or create project task
        ticket._create_or_update_project_task()
       
        return {'type': 'ir.actions.act_window_close'}
class SoftwareEscalateCEOWizard(models.TransientModel):
    _name = 'software.escalate.ceo.wizard'
    _description = 'Escalate to CEO'
    ticket_id = fields.Many2one('ticket.helpdesk.software', required=True)
    ceo_user_id = fields.Many2one(
        'res.users',
        string='CEO',
        required=True,
        domain=lambda self: [('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_ceo').id)]
    )
    reason = fields.Text(string='Escalation Reason', required=True)
   
    def action_escalate(self):
        self.ensure_one()
        ticket = self.ticket_id
       
        ticket.write({
            'escalation_level': 'ceo',
            'escalated_to_ceo_id': self.ceo_user_id.id,
            'escalation_reason': self.reason,
            'assigned_user_id': self.ceo_user_id.id,
        })
       
        # Send notification
        ticket._send_escalation_notification(self.ceo_user_id, 'ceo')
       
        # Update or create project task
        ticket._create_or_update_project_task()
       
        return {'type': 'ir.actions.act_window_close'}
class ProjectTask(models.Model):
    _inherit = 'project.task'
    ticket_id = fields.Many2one(
        'ticket.helpdesk.software',
        string='Software Support Ticket',
        ondelete='cascade', # CRITICAL: CASCADE deletes task when ticket deleted
        readonly=True,
        index=True
    )