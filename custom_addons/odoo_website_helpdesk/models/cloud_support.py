from odoo import api, fields, models, _, registry, SUPERUSER_ID
from odoo.exceptions import ValidationError
from datetime import datetime,timedelta
import pytz
import logging
import threading
import xmlrpc.client
import time

_logger = logging.getLogger(__name__)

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

    # Severity Override for Cloud (SLA)
    severity = fields.Selection([
        ('critical', 'Critical'),
        ('high', 'High'),
        ('normal', 'Normal')    
    ], string='Severity', default='normal', tracking=True, required=True, help="SLA Severity Level")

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
    
    # Project Task Integration
    external_task_id = fields.Integer(string='External Task ID', readonly=True, copy=False)
    project_task_id = fields.Many2one('project.task', string='Local Task (Deprecated)', ondelete='set null', readonly=True)


    # Visibility flags
    can_assign = fields.Boolean(compute='_compute_action_visibility', store=False)
    can_escalate = fields.Boolean(compute='_compute_action_visibility', store=False)
    can_escalate_to_ceo = fields.Boolean(compute='_compute_action_visibility', store=False)

    is_cloud_engineer = fields.Boolean(compute='_compute_is_cloud_engineer', store=False)
    is_cloud_finance = fields.Boolean(compute='_compute_is_cloud_finance', store=False)
    is_cloud_manager = fields.Boolean(compute='_compute_is_cloud_manager', store=False)
    
    # Helper for Search Filter "Assigned to Me"
    is_financial_unassigned_visible = fields.Boolean(
        string="Is Financial Unassigned Visible",
        compute="_compute_is_financial_unassigned_visible",
        search="_search_is_financial_unassigned_visible"
    )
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
    # escalated_badge_visible = fields.Boolean(
    #     string="Show Escalated Badge",
    #     compute='_compute_escalated_badge_visible',
    #     store=False
    # )
    escalated_manager_badge_visible = fields.Boolean(
        string="Show Escalated to Manager Badge",
        compute='_compute_escalated_badges',
        store=False
    )
    escalated_ceo_badge_visible = fields.Boolean(
        string="Show Escalated to CEO Badge",
        compute='_compute_escalated_badges',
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
    ], string="Affected Component(s)", default='vm')
    instance_ids = fields.Char(string="VM / Instance ID(s)")
    error_logs = fields.Text(string="Error Messages / Logs")
    issue_time = fields.Datetime(string="Time of Issue Occurrence")

    # Financial-specific fields
    invoice_id = fields.Char(string="Invoice / Transaction ID")
    billing_period = fields.Char(string="Billing Period")
    billing_description = fields.Text(string="Billing Issue Description")
    
    # Management-specific fields
   
    management_reason = fields.Text(string="Reason for Management Attention")
    discussion_channel_id = fields.Many2one(
            'mail.channel',
            string="Discussion Channel",
            ondelete="set null"
        )
    
    # SLA Fields
    sla_deadline = fields.Datetime(string="Response Deadline", tracking=True)
    sla_remaining_time = fields.Char(string="Time Remaining", compute="_compute_sla_remaining_time")
    

    @api.depends_context('uid')
    @api.depends('issue_type', 'assigned_user_id')
    def _compute_is_financial_unassigned_visible(self):
        # We can't easily compute this for all records efficiently in Python for a search domain
        # But we need it to be searchable. Thus we implement _search method.
        # The compute is for form/view display if needed.
        user = self.env.user
        is_manager = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager') in user.groups_id
        is_finance = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_finance') in user.groups_id
        
        for ticket in self:
            if ticket.issue_type == 'financial' and not ticket.assigned_user_id:
                ticket.is_financial_unassigned_visible = (is_manager or is_finance)
            else:
                ticket.is_financial_unassigned_visible = False

    def _search_is_financial_unassigned_visible(self, operator, value):
        if operator in ('=', '!=') and value in (True, False):
             # Logic: Return domain that matches tickets where:
             # Issue=Financial AND Assigned=False AND (User is in Group)
             # If User NOT in group, then this returns Empty/False for all.
             
             user = self.env.user
             is_allowed = user.has_group('odoo_website_helpdesk.helpdesk_cloud_manager') or \
                          user.has_group('odoo_website_helpdesk.helpdesk_cloud_finance')
             
             if not is_allowed:
                 return [('id', '=', -1)] # Match nothing
                 
             op = '=' if (operator == '=' and value is True) or (operator == '!=' and value is False) else '!='
             
             if op == '=':
                 return [('issue_type', '=', 'financial'), ('assigned_user_id', '=', False)]
             else:
                 return ['|', ('issue_type', '!=', 'financial'), ('assigned_user_id', '!=', False)]
        return []


    @api.depends('sla_deadline', 'stage_id', 'issue_fixed')
    def _compute_sla_remaining_time(self):
        for ticket in self:
            if not ticket.sla_deadline:
                ticket.sla_remaining_time = False
                continue
            
            # Stop timer if resolved
            if ticket.issue_fixed == 'yes' or (ticket.stage_id and ticket.stage_id.name in ['Done', 'Closed']):
                 ticket.sla_remaining_time = "Resolved"
                 continue

            now = fields.Datetime.now()
            delta = ticket.sla_deadline - now
            
            if delta.total_seconds() > 0:
                hours, remainder = divmod(delta.total_seconds(), 3600)
                minutes, seconds = divmod(remainder, 60)
                ticket.sla_remaining_time = f"{int(hours)}h {int(minutes)}m"
            else:
                ticket.sla_remaining_time = "Overdue"
    
    @api.model
    def create(self, vals):
        # 1. Prepare basic ticket values
        if 'stage_id' not in vals:
            draft_stage = self.env.ref('odoo_website_helpdesk.stage_draft', raise_if_not_found=False)
            if draft_stage:
                vals['stage_id'] = draft_stage.id

        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('ticket.helpdesk.cloud') or _('New')

        # SLA Calculation
        severity = vals.get('severity', 'normal')
        sla_hours = 8  # Default Normal
        if severity == 'critical':
            sla_hours = 2
        elif severity == 'high':
            sla_hours = 4
        
        # Calculate deadline from NOW (since create_date isn't set yet, use fields.Datetime.now())
        vals['sla_deadline'] = fields.Datetime.now() + timedelta(hours=sla_hours)

        # 2. Create the ticket record FIRST
        ticket = super(TicketHelpdeskCloud, self).create(vals)

        # explicitely add customer as follower for portal chatter
        if ticket.customer_id:
             ticket.message_subscribe(partner_ids=[ticket.customer_id.id])

        # 3. Auto-assign logic
        issue_type = ticket.issue_type
        assigned_user = False

        if issue_type == 'technical':
            engineer_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer', raise_if_not_found=False)
            if engineer_group and engineer_group.users:
                assigned_user = engineer_group.users[0]
        
        elif issue_type == 'financial':
            # Notify BOTH Manager and Finance teams, but do NOT auto-assign
            manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager', raise_if_not_found=False)
            finance_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_finance', raise_if_not_found=False)
            
            recipients = []
            if manager_group: recipients += manager_group.users.ids
            if finance_group: recipients += finance_group.users.ids
            
            if recipients:
                # Deduplicate
                recipients = list(set(recipients))
                ticket._send_notification(
                    title="New Financial Support Ticket",
                    message=f"New Financial Ticket {ticket.name} has been created.\nSubject: {ticket.subject}",
                    user_ids=self.env['res.users'].browse(recipients)
                )
            # assigned_user remains False

        elif issue_type == 'management':
            manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager', raise_if_not_found=False)
            if manager_group and manager_group.users:
                assigned_user = manager_group.users[0]

        if assigned_user:
            ticket.write({
                'assigned_user_id': assigned_user.id,
                'formally_assigned': False,
            })
            # Note: write() above will trigger _create_or_update_project_task() 
            # via the write method override (line 1089), so no need to call it explicitly here



        # --- Create real-time discussion channel (SAFE GUARDED) ---
        if 'mail.channel' in self.env:
            partner_ids = []

            # Add customer (ticket.customer_id is already the res.partner record)
            if ticket.customer_id:
                partner_ids.append(ticket.customer_id.id)

            # Add initial assignee if auto-assigned
            if ticket.assigned_user_id and ticket.assigned_user_id.partner_id:
                partner_ids.append(ticket.assigned_user_id.partner_id.id)

            if partner_ids:
                try:
                    channel = self.env['mail.channel'].sudo().create({
                        'name': _('%s: %s') % (ticket.name, ticket.subject or ticket.description[:50] or _('Support Ticket')),
                        'channel_type': 'channel',
                        'public': 'private',
                        'email_send': False,
                        'channel_partner_ids': [(6, 0, partner_ids)],
                    })
                    ticket.discussion_channel_id = channel.id
                except Exception as e:
                    _logger.warning("Failed to create discussion channel for ticket %s: %s", ticket.name, e)
        else:
            _logger.info("mail.channel model not available - skipping discussion channel creation for ticket %s", ticket.name)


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
        This updates GROUPS even if the user already exists.
        """
        if not local_user or not local_user.login:
             return False

        email = local_user.login
        
        try:
            # Helper to find group ID by xml_id
            def get_group_id(xml_id):
                module, name = xml_id.split('.')
                res = models.execute_kw(db, uid, password, 'ir.model.data', 'search_read', 
                                      [[['module', '=', module], ['name', '=', name]]], 
                                      {'fields': ['res_id'], 'limit': 1})
                return res[0]['res_id'] if res else False

            internal_group_id = get_group_id('base.group_user')
            project_group_id = get_group_id('project.group_project_user')
            
            groups_to_add = []
            if internal_group_id:
                groups_to_add.append(internal_group_id)
            if project_group_id:
                groups_to_add.append(project_group_id)

            # 1. Search
            ext_user_ids = models.execute_kw(db, uid, password, 'res.users', 'search', [[['login', '=', email]]])
            
            if ext_user_ids:
                # USER EXISTS: Ensure they have the groups
                ext_user_id = ext_user_ids[0]
                if groups_to_add:
                    # (4, id) = Link to existing record
                    group_cmds = [(4, gid) for gid in groups_to_add]
                    try:
                        models.execute_kw(db, uid, password, 'res.users', 'write', [[ext_user_id], {'groups_id': group_cmds}])
                        _logger.info(f"Updated groups for existing external user {email}")
                    except Exception as e:
                        _logger.warning(f"Failed to update groups for {email}: {e}")
                return ext_user_id
            
            # 2. Create if missing
            _logger.info(f"External user not found for {email}. Creating...")
            
            user_vals = {
                'name': local_user.name,
                'login': email,
                'email': email,
                'password': 'password123', # Set a default password
                'groups_id': [(6, 0, groups_to_add)] if groups_to_add else [],
                'company_id': 1, # Default company
            }
            
            new_user_id = models.execute_kw(db, uid, password, 'res.users', 'create', [user_vals])
            _logger.info(f"Created external user {email} (ID: {new_user_id})")
            return new_user_id

        except Exception as e:
            _logger.error("Failed to ensure external user: %s", str(e))
            return False

    def _create_or_update_project_task(self):
        """
        Trigger asynchronous task synchronization for Cloud Support.
        Spawns a thread to handle the external XML-RPC call.
        """
        self.ensure_one()
        
        data = {
            'ticket_id': self.id,
            'subject': self.subject or self.name,
            'description': self.description or '',
            'issue_fixed': self.issue_fixed,
            'assigned_user_id': self.assigned_user_id.id,
            'assigned_user_name': self.assigned_user_id.name,
            'assigned_user_login': self.assigned_user_id.login,
            'external_task_id': self.external_task_id,
            'db_name': self.env.cr.dbname,
        }

        thread = threading.Thread(target=self._sync_external_task_worker, args=(data,))
        thread.start()

    def _sync_external_task_worker(self, data):
        """
        Worker method running in a separate thread.
        Establishes its own cursor and environment.
        """
        db_registry = registry(data['db_name'])
        with db_registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            
            try:
                # 1. Get Credentials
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

                # 3. Resolve Project (Cloud Support)
                project_name = 'Cloud Support'
                project_ids = models.execute_kw(db, uid, password, 'project.project', 'search', [[['name', '=', project_name]]])
                if project_ids:
                    project_id = project_ids[0]
                else:
                    project_id = models.execute_kw(db, uid, password, 'project.project', 'create', [{'name': project_name}])

                # 4. Resolve Assignee
                assignee_ids = []
                if data.get('assigned_user_id') and data.get('assigned_user_login'):
                    TicketModel = env['ticket.helpdesk.cloud']
                    # Retry fetching user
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
                # Use negative timestamp for sequence to ensure newest tasks appear first
                import time
                task_vals = {
                    'name': data['subject'],
                    'project_id': project_id,
                    'description': data['description'],
                    'sequence': -int(time.time()),  # Negative timestamp ensures descending order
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
                
                # 8. Write back to local ticket
                if new_task_id:
                    Ticket = env['ticket.helpdesk.cloud']
                    ticket = Ticket.browse(data['ticket_id'])
                    
                    found = False
                    for i in range(5):
                        if ticket.exists():
                            found = True
                            break
                        time.sleep(1)
                        ticket = Ticket.browse(data['ticket_id'])
                    
                    if found:
                        ticket.write({'external_task_id': new_task_id})
                        cr.commit()
                        _logger.info(f"External Task {new_task_id} linked to Cloud Ticket {data['ticket_id']}")
                    else:
                        _logger.error(f"Cloud Ticket {data['ticket_id']} not found to link external task.")

            except Exception as e:
                _logger.error("Error in External Task Worker (Cloud): %s", str(e))
                cr.rollback()

    

   
    @api.depends('assigned_user_id', 'stage_id.name', 'formally_assigned', 'escalated', 'escalated_to_ceo')
    def _compute_assigned_badge_visible(self):
        for ticket in self:
            in_progress = ticket.stage_id.name == 'In Progress' if ticket.stage_id else False
            ticket.assigned_badge_visible = (
                in_progress
                and bool(ticket.assigned_user_id)
                and ticket.formally_assigned
                and not ticket.escalated
                and not ticket.escalated_to_ceo
            )
    
    # @api.depends('escalated', 'escalated_to_ceo', 'stage_id.name')
    # def _compute_escalated_badge_visible(self):
    #     for ticket in self:
    #         in_progress = ticket.stage_id.name == 'In Progress' if ticket.stage_id else False
    #         ticket.escalated_badge_visible = (
    #             in_progress and (ticket.escalated or ticket.escalated_to_ceo)
    #         )
    @api.depends('escalated', 'escalated_to_ceo', 'stage_id.name')
    def _compute_escalated_badges(self):
        for ticket in self:
            in_progress = ticket.stage_id.name == 'In Progress' if ticket.stage_id else False

            ticket.escalated_manager_badge_visible = (
                in_progress and ticket.escalated and not ticket.escalated_to_ceo
            )
            ticket.escalated_ceo_badge_visible = (
                in_progress and ticket.escalated_to_ceo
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

    def _resolve_ticket_internal(self):
        """Internal method to perform resolution steps."""
        # Find Done stage
        done_stage = self.env['ticket.stage'].search([('name', '=', 'Done')], limit=1)
        if not done_stage:
            done_stage = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)

        if not done_stage:
            raise ValidationError(_("No 'Done' or closing stage configured."))

        # Set issue_fixed to yes and move to Done stage
        self.write({
            'issue_fixed': 'yes',
            'stage_id': done_stage.id,
        })

        # Send resolution notification
        self._send_resolution_notification()

        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def action_mark_resolved(self):
        """Mark ticket as resolved - prompt for comment if Management ticket."""
        self.ensure_one()
        
        # If Management Ticket (likely resolved by CEO), ask for comment
        if self.issue_type == 'management':
            return {
                'name': _('Resolve Ticket'),
                'type': 'ir.actions.act_window',
                'res_model': 'cloud.resolve.ticket.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {'default_ticket_id': self.id}
            }

        # Standard resolution for others
        self._resolve_ticket_internal()
        
        # Optional: post a message in chatter
        self.message_post(
            body=_("Ticket marked as resolved by %s") % self.env.user.name,
            subject=_("Resolved")
        )

        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
        
    @api.depends('stage_id.name', 'issue_type', 'assigned_user_id', 'issue_fixed', 'is_cloud_engineer',
             'is_assignee', 'is_cloud_finance', 'is_cloud_manager', 'escalated', 'escalated_to_ceo', 'formally_assigned')
    def _compute_action_visibility(self):
        for ticket in self:
            in_progress = ticket.stage_id.name == 'In Progress' if ticket.stage_id else False
            not_resolved = ticket.issue_fixed != 'yes'

            # Default: hide all
            ticket.can_assign = False
            ticket.can_escalate = False
            ticket.can_escalate_to_ceo = False

            if ticket.issue_type == 'technical':
                # Engineers can assign (only if not already formally assigned)
                ticket.can_assign = (
                    in_progress
                    and ticket.is_cloud_engineer
                    and not_resolved
                    and not ticket.formally_assigned
                )
                # Assignee (engineer) can escalate to manager
                ticket.can_escalate = (
                    in_progress
                    and ticket.is_assignee
                    and not ticket.escalated
                    and not_resolved
                )

            elif ticket.issue_type == 'financial':
                # Cloud Manager OR Finance Team can assign
                ticket.can_assign = (
                    in_progress
                    and (ticket.is_cloud_manager or ticket.is_cloud_finance)
                    and not_resolved
                    and not ticket.formally_assigned 
                )
                # No escalation allowed for financial tickets
                ticket.can_escalate = False

            elif ticket.issue_type == 'management':
                # No assign button at all
                ticket.can_assign = False
                # No escalate to manager (already with manager)
                ticket.can_escalate = False

            # Escalate to CEO: Only Cloud Manager, for management or already escalated tickets
            ticket.can_escalate_to_ceo = (
                (ticket.issue_type == 'management' or ticket.escalated)
                and in_progress
                and ticket.is_cloud_manager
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
    def get_cloud_portal_dashboard_data(self, filter_issue_type='all'):
        self = self.sudo()
        user = self.env.user

        # Base domain
        domain = []
        dashboard_mode = 'portal'

        if user.has_group('base.group_portal') and not user.has_group('base.group_user'):
            partner = user.partner_id
            if not partner:
                return self._empty_dashboard_data()
            domain = [('customer_id', '=', partner.id)]
        else:
            is_engineer = user.has_group('odoo_website_helpdesk.helpdesk_cloud_engineer')
            is_finance = user.has_group('odoo_website_helpdesk.helpdesk_cloud_finance')
            is_manager = user.has_group('odoo_website_helpdesk.helpdesk_cloud_manager') or \
                        user.has_group('odoo_website_helpdesk.helpdesk_ceo')

            if is_engineer and not (is_finance or is_manager):
                domain = [('issue_type', '=', 'technical')]
                dashboard_mode = 'engineer'
            elif is_finance and not is_manager:
                domain = [('issue_type', '=', 'financial')]
                dashboard_mode = 'finance'
            elif is_manager:
                dashboard_mode = 'manager'

        # Apply filter for manager
        if dashboard_mode == 'manager' and filter_issue_type != 'all':
            domain.append(('issue_type', '=', filter_issue_type))

        # === Get all stage counts ===
        stage_data = self.read_group(domain, ['stage_id'], ['stage_id'])
        stage_map = {}
        for item in stage_data:
            stage_name = item['stage_id'][1] if item['stage_id'] else 'Unknown'
            stage_map[stage_name] = item['stage_id_count']

        # === Calculate counts ===
        total = sum(stage_map.values())
        pending = stage_map.get('Inbox', 0) + stage_map.get('Draft', 0)
        in_progress = stage_map.get('In Progress', 0)
        resolved = stage_map.get('Done', 0) + stage_map.get('Closed', 0)

        # === Bar Chart: Tickets by Stage ===
        by_stage = {
            'labels': ['Inbox', 'In Progress', 'Done', 'Closed'],
            'datasets': [{
                'label': 'Tickets',
                'data': [
                    stage_map.get('Inbox', 0),
                    stage_map.get('In Progress', 0),
                    stage_map.get('Done', 0),
                    stage_map.get('Closed', 0),
                ],
                'backgroundColor': ['#ff6b6b', '#ffd60a', '#4cc9f0', '#06d6a0']
            }]
        }

        # === Pie Chart: By Issue Type (only for Manager + "All") ===
        if dashboard_mode == 'manager' and filter_issue_type == 'all':
            issue_data = self.read_group(domain, ['issue_type'], ['issue_type'])
            by_issue_type = {
                'labels': [d.get('issue_type', 'Unknown') or 'Unknown' for d in issue_data],
                'datasets': [{
                    'label': 'Tickets',
                    'data': [d['issue_type_count'] for d in issue_data],
                    'backgroundColor': ['#4361ee', '#ff6b6b', '#ffd60a']
                }]
            }
        else:
            by_issue_type = by_stage  # Fallback

        # === Line Chart: By Severity ===
        severity_data = self.read_group(domain, ['severity'], ['severity'])
        severity_labels = []
        severity_counts = []
        for item in severity_data:
            label = (item['severity'] or 'normal').title()
            severity_labels.append(label)
            severity_counts.append(item['severity_count'])

        by_severity = {
            'labels': severity_labels or ['Normal'],
            'datasets': [{
                'label': 'Tickets',
                'data': severity_counts or [0],
                'backgroundColor': 'rgba(67, 97, 238, 0.15)',
                'borderColor': '#4361ee',
                'fill': True
            }]
        }

        # === NEW: Customer Rating Summary ===
        rating_summary = self._get_rating_summary(domain)

        return {
            'total': total,
            'pending': pending,                    
            'in_progress': in_progress,
            'resolved': resolved,
            'dashboard_mode': dashboard_mode,
            'current_filter': filter_issue_type,
            'by_stage': by_stage,
            'by_issue_type': by_issue_type,
            'by_severity': by_severity,
            'dashboard_domain': domain,
            'rating_average': rating_summary['average'],
            'rating_total': rating_summary['total_rated'],
            'rating_distribution': rating_summary['distribution'],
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
            'report_name': 'odoo_website_helpdesk.action_report_cloud_ticket',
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
        # STAGE VALIDATION
        if 'stage_id' in vals:
            for ticket in self:
                target_stage = self.env['ticket.stage'].browse(vals['stage_id'])
                
                # Use issue_fixed from vals if present, otherwise from record
                is_resolved = vals.get('issue_fixed') == 'yes' or (vals.get('issue_fixed') is None and ticket.issue_fixed == 'yes')
                
                # 1. Validation for moving to "Done" (Manual move prevention)
                if target_stage.name == 'Done' and not is_resolved:
                     raise ValidationError(_("Ticket cannot be closed until customer confirms resolution. Use the 'Mark Resolved' button or wait for customer confirmation."))

                # 2. Validation for moving to "Closed"
                # "you can not move to closed ,untill the ticket is resolved."
                if target_stage.name in ['Closed', 'Close'] and not is_resolved:
                    raise ValidationError(_("You cannot move to closed, until the ticket is resolved."))

        # Update SLA if severity changes
        if 'severity' in vals:
            for ticket in self:
                severity = vals['severity']
                sla_hours = 8
                if severity == 'critical':
                    sla_hours = 2
                elif severity == 'high':
                    sla_hours = 4
                
                # Base calculation on Create Date to keep original timeline, or Now?
                # Usually SLA is from *Creation*.
                create_date = ticket.create_date or fields.Datetime.now()
                new_deadline = create_date + timedelta(hours=sla_hours)
                
                # We can't update 'sla_deadline' inside the loop easily with vals unless we handle batch.
                # Better to write individually or let super handle it and then correct?
                # Let's add to vals IF it's a single record or if all have same create_date (unlikely).
                # Actually, iterate and write IS safer.
                ticket.sudo().write({'sla_deadline': new_deadline})

        # Track old assignee for notification
        old_assigned = {t.id: t.assigned_user_id.id for t in self}

        # Detect if this write is part of an escalation (set by wizards)
        is_escalation = self.env.context.get('from_escalation', False)
        is_auto_assign = self.env.context.get('from_auto_assign', False)

        res = super().write(vals)

        # Update project task if assignment or relevant status changes
        if any(key in vals for key in ['assigned_user_id', 'escalated', 'escalated_to_ceo', 'issue_fixed']):
            for ticket in self:
                # Avoid recursion if _create_or_update_project_task calls write (it creates task/updates task, but doesn't write to ticket except project_task_id)
                # But wait, create_or_update writes to ticket to set project_task_id. 
                # That write might trigger this again? 
                # 'project_task_id' is NOT in the list of keys we check, so safe.
                ticket._create_or_update_project_task()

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
        
        # ─── Sync channel members when assignment/escalation changes ──────
        for ticket in self:
            if not ticket.discussion_channel_id:
                continue

            new_partners = self.env['res.partner']

            # New assignee
            if 'assigned_user_id' in vals and ticket.assigned_user_id:
                new_partners |= ticket.assigned_user_id.partner_id

            # Escalation → add manager/ceo if not already there
            if ticket.escalated and ticket.escalated_by:
                new_partners |= ticket.escalated_by.partner_id
            if ticket.escalated_to_ceo:
                # If you have ceo user reference → add here
                # e.g. ceo = self.env.ref('base.user_admin', raise_if_not_found=False)
                # if ceo: new_partners |= ceo.partner_id
                pass

            if new_partners:
                ticket.discussion_channel_id.sudo().write({
                    'channel_partner_ids': [(4, p.id) for p in new_partners.ids]
                })

        return res
    
    def action_open_discussion_channel(self):
        self.ensure_one()

        if not self.discussion_channel_id:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Chat Not Available',
                    'message': 'Discussion channel is missing or invalid.',
                    'type': 'warning',
                    'sticky': False,
                }
            }

        channel = self.discussion_channel_id

        # Ensure current user is member of the channel
        partner = self.env.user.partner_id
        if partner not in channel.channel_partner_ids:
            channel.sudo().channel_partner_ids += partner

        # For portal users: open with token (works even if not member, but we add them anyway)
        if self.env.user.has_group('base.group_portal'):
            token = channel.access_token or ''
            portal_url = f"/mail/channel/{channel.id}/{token}"
            return {
                'type': 'ir.actions.act_url',
                'url': portal_url,
                'target': 'new',
            }

        # Internal users
        return {
            'name': 'Ticket Chat',
            'type': 'ir.actions.act_window',
            'res_model': 'mail.channel',
            'res_id': channel.id,
            'views': [[False, 'mail.channel_form_persistent']],
            'target': 'current',
        }
    def action_customer_resolve(self):
        """Called from portal - customer marks ticket resolved"""
        self.ensure_one()
        if self.issue_fixed == 'yes' or self.stage_id.name in ('Done', 'Closed'):
            return

        # Find Done stage (same logic as internal resolve)
        done_stage = self.env['ticket.stage'].search([('name', '=', 'Done')], limit=1)
        if not done_stage:
            done_stage = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)

        self.write({
            'issue_fixed': 'yes',
            'stage_id': done_stage.id if done_stage else False,
        })

        # Notifications
        self._send_resolution_notification()

        # Post in chatter
        message = _("The customer has marked this ticket as resolved.")
        self.message_post(body=message, subject=_("Resolved by Customer"))

        # Post in real-time chat channel if exists
        if self.discussion_channel_id:
            self.discussion_channel_id.message_post(
                body=message,
                author_id=self.customer_id.partner_id.id if self.customer_id else self.env.user.partner_id.id,
                message_type='comment',
                subtype_xmlid='mail.mt_comment',
            )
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

            # Intercept Management Ticket Resolution to ask for comment (CEO)
            if ticket.issue_type == 'management' and new_value == 'yes':
                 return {
                    'name': _('Resolve Ticket'),
                    'type': 'ir.actions.act_window',
                    'res_model': 'cloud.resolve.ticket.wizard',
                    'view_mode': 'form',
                    'target': 'new',
                    'context': {'default_ticket_id': ticket.id}
                }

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

    ticket_id = fields.Many2one('ticket.helpdesk.cloud', required=True, ondelete='cascade')
    assigned_user_id = fields.Many2one(
        'res.users',
        string="Assign To",
        required=True,
    )
    reason = fields.Text(string="Reason")

    @api.depends('ticket_id.issue_type')
    def _compute_assigned_user_id_domain(self):
        for wizard in self:
            domain = []
            issue_type = wizard.ticket_id.issue_type
            if issue_type == 'technical':
                group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer', raise_if_not_found=False)
            elif issue_type == 'financial':
                # Allow assigning to ANY user (no domain restriction)
                group = False
            else:  # management or fallback
                eng = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_engineer', raise_if_not_found=False)
                fin = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_finance', raise_if_not_found=False)
                mgr = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager', raise_if_not_found=False)
                users = (eng.users if eng else self.env['res.users']) | \
                        (fin.users if fin else self.env['res.users']) | \
                        (mgr.users if mgr else self.env['res.users'])
                wizard.assigned_user_id = False
                wizard.domain_assigned_user_id = [('id', 'in', users.ids)]
                return

            if group and group.users:
                domain = [('id', 'in', group.users.ids)]
            wizard.domain_assigned_user_id = domain

    domain_assigned_user_id = fields.Binary(compute='_compute_assigned_user_id_domain')

    def action_assign_ticket(self):
        self.ensure_one()
        ticket = self.ticket_id

        # Move to In Progress if still in Inbox/Draft
        progress_stage = self.env.ref('odoo_website_helpdesk.stage_progress', raise_if_not_found=False)
        if progress_stage and ticket.stage_id.name in ('Inbox', 'Draft'):
            ticket.stage_id = progress_stage.id

        # Capture old assignee before write
        old_assignee_id = ticket.assigned_user_id.id if ticket.assigned_user_id else None

        # Perform the assignment
        ticket.write({
            'assigned_user_id': self.assigned_user_id.id,
            'formally_assigned': True,
            'reason': self.reason or False,
        })

        # === SEND NOTIFICATION MANUALLY (Most Reliable) ===
        if old_assignee_id != self.assigned_user_id.id:
            ticket._send_assignment_notification(old_assignee_id)

        # Force reload so buttons/badges update instantly
        return {'type': 'ir.actions.act_window_close'}

class CloudEscalateWizard(models.TransientModel):
    _name = 'cloud.escalate.wizard'
    _description = 'Escalate Cloud Ticket to Manager'

    ticket_id = fields.Many2one('ticket.helpdesk.cloud', required=True, ondelete='cascade')
    manager_id = fields.Many2one(
        'res.users',
        string="Escalate to Manager",
        required=True,
        domain="[('groups_id', 'in', manager_group_id)]"
    )
    reason = fields.Text(string="Reason for Escalation", required=True)

    manager_group_id = fields.Many2one('res.groups', compute='_compute_manager_group_id')

    @api.depends('ticket_id')
    def _compute_manager_group_id(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager', raise_if_not_found=False)
        for wizard in self:
            wizard.manager_group_id = group.id if group else False

    def action_escalate(self):
        self.ensure_one()
        ticket = self.ticket_id

        if not self.manager_id:
            raise ValidationError(_("Please select a manager to escalate to."))

        old_assignee_id = ticket.assigned_user_id.id if ticket.assigned_user_id else None

        # Move to In Progress if needed
        progress_stage = self.env.ref('odoo_website_helpdesk.stage_progress', raise_if_not_found=False)
        if progress_stage and ticket.stage_id.name in ('Inbox', 'Draft'):
            ticket.stage_id = progress_stage.id

        ticket.with_context(from_escalation=True).write({
            'assigned_user_id': self.manager_id.id,
            'escalated': True,
            'escalated_by': self.env.user.id,
            'reason': self.reason,
            'formally_assigned': True,
        })

        # Notify new assignee (manager)
        if old_assignee_id != self.manager_id.id:
            ticket._send_assignment_notification(old_assignee_id)

        return {'type': 'ir.actions.act_window_close'}

class CloudEscalateToCeoWizard(models.TransientModel):
    _name = 'cloud.escalate.to.ceo.wizard'
    _description = 'Escalate Cloud Ticket to CEO'

    ticket_id = fields.Many2one('ticket.helpdesk.cloud', required=True, ondelete='cascade')
    ceo_id = fields.Many2one(
        'res.users',
        string="Escalate to CEO",
        required=True,
        domain="[('groups_id', 'in', ceo_group_id)]"
    )
    reason = fields.Text(string="Reason for Escalation to CEO", required=True)

    ceo_group_id = fields.Many2one('res.groups', compute='_compute_ceo_group_id')

    @api.depends('ticket_id')
    def _compute_ceo_group_id(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_ceo', raise_if_not_found=False)
        if not group:
            group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager', raise_if_not_found=False)
        for wizard in self:
            wizard.ceo_group_id = group.id if group else False

    def action_escalate_to_ceo(self):
        self.ensure_one()
        ticket = self.ticket_id

        if not self.ceo_id:
            raise ValidationError(_("Please select a CEO to escalate to."))

        old_assignee_id = ticket.assigned_user_id.id if ticket.assigned_user_id else None

        progress_stage = self.env.ref('odoo_website_helpdesk.stage_progress', raise_if_not_found=False)
        if progress_stage and ticket.stage_id.name in ('Inbox', 'Draft'):
            ticket.stage_id = progress_stage.id

        ticket.with_context(from_escalation=True).write({
            'assigned_user_id': self.ceo_id.id,
            'escalated_to_ceo': True,
            'escalated_by': self.env.user.id,
            'reason': self.reason,
            'formally_assigned': True,
        })

        if old_assignee_id != self.ceo_id.id:
            ticket._send_assignment_notification(old_assignee_id)

        return {'type': 'ir.actions.act_window_close'}


class CloudResolveTicketWizard(models.TransientModel):
    _name = 'cloud.resolve.ticket.wizard'
    _description = 'Resolve Cloud Ticket with Comment'

    ticket_id = fields.Many2one('ticket.helpdesk.cloud', required=True, ondelete='cascade')
    resolution_comment = fields.Text(string="Resolution Comment", required=True, help="Explanation of how the issue was resolved.")

    def action_confirm_resolution(self):
        self.ensure_one()
        ticket = self.ticket_id

        # 1. Update ticket status (Internal Logic)
        ticket._resolve_ticket_internal()

        # 2. Post Comment to Chatter
        ticket.message_post(
            body=_("Resolution Comment by %s: %s") % (self.env.user.name, self.resolution_comment),
            subject=_("Resolved with Comment")
        )

        # 3. Notify Cloud Department Manager
        # Logic: Find 'Cloud Department Manager' group users and notify them.
        manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_manager', raise_if_not_found=False)
        if manager_group:
            # Filter out current user (CEO) if they are in manager group (likely) to avoid self-notify?
            # User requirement: "notify the cloud dept manager"
            # If CEO is also manager, they shouldn't be notified? Standard is usually to notify others.
            recipients = manager_group.users.filtered(lambda u: u.id != self.env.uid)
            
            if recipients:
                ticket._send_notification(
                    title="Management Ticket Resolved by CEO",
                    message=f"Ticket {ticket.name} has been resolved by {self.env.user.name}.\n\nComment: {self.resolution_comment}",
                    user_ids=recipients
                )

        return {'type': 'ir.actions.act_window_close'}


class ProjectTask(models.Model):
    _inherit = 'project.task'

    cloud_ticket_id = fields.Many2one(
        'ticket.helpdesk.cloud',
        string='Cloud Support Ticket',
        ondelete='cascade',
        readonly=True,
        index=True
    )
