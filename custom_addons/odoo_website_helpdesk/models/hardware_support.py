from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime, timedelta
import logging
import threading
import xmlrpc.client
import time
from odoo import registry, SUPERUSER_ID

_logger = logging.getLogger(__name__)

class TicketHelpdeskHardware(models.Model):
    """
    Hardware Support Ticket - Similar structure & behavior to Cloud tickets
    """
    _name = 'ticket.helpdesk.hardware'
    _description = 'Hardware Support Ticket'
    _inherit = ['ticket.helpdesk', 'mail.thread', 'mail.activity.mixin', 'portal.mixin']

    # ─── Core Fields ───────────────────────────────────────────────────────────
    issue_type = fields.Selection([
        ('technical', 'Technical Issue'),
        ('financial', 'Financial / Billing Issue'),
        ('management', 'Management / Escalation'),
    ], string='Issue Type', required=True, tracking=True)

    # Hardware specific
    hardware_product_ids = fields.Many2many(
        'product.product',
        string='Related Products',
        domain="[('type','in',['product','consu'])]"
    )
    total_cost = fields.Float(
        string='Estimated Total Value',
        compute='_compute_total_cost',
        store=True
    )

    # Workflow control fields (mirroring cloud approach)
    formally_assigned = fields.Boolean(
        string='Formally Assigned',
        default=False,
        tracking=True,
        help="Set when assigned through Assign wizard"
    )
    escalated = fields.Boolean(
        string="Escalated to Manager",
        default=False,
        tracking=True
    )
    escalated_to_dceo = fields.Boolean(
        string="Escalated to D/CEO",
        default=False,
        tracking=True
    )
    escalated_by = fields.Many2one(
        'res.users',
        string="Escalated By",
        tracking=True
    )
    
    # External Integration Fields
    external_task_id = fields.Integer(string='External Task ID', readonly=True, copy=False)
    external_crm_id = fields.Integer(string='External CRM ID', readonly=True, copy=False)
    external_sale_id = fields.Integer(string='External Sale ID', readonly=True, copy=False)

    # Computed visibility & permission flags
    can_assign = fields.Boolean(compute='_compute_action_visibility', store=False)
    can_escalate = fields.Boolean(compute='_compute_action_visibility', store=False)

    # User group membership (mirroring cloud)
    is_sales = fields.Boolean(compute='_compute_is_sales')
    is_maintenance = fields.Boolean(compute='_compute_is_maintenance')
    is_finance = fields.Boolean(compute='_compute_is_finance')
    is_hardware_manager = fields.Boolean(compute='_compute_is_hardware_manager')
    is_dceo = fields.Boolean(compute='_compute_is_dceo')

    # Badge visibility (very similar to cloud)
    assigned_badge_visible = fields.Boolean(compute='_compute_badges')
    escalated_manager_badge_visible = fields.Boolean(compute='_compute_badges')
    escalated_dceo_badge_visible = fields.Boolean(compute='_compute_badges')

    # Resolve visibility (similar to cloud)
    issue_fixed_visible = fields.Boolean(compute='_compute_issue_fixed_visible')

    # ─── COMPUTES ──────────────────────────────────────────────────────────────

    @api.depends('hardware_product_ids.lst_price')
    def _compute_total_cost(self):
        for record in self:
            record.total_cost = sum(p.lst_price for p in record.hardware_product_ids)

    @api.depends_context('uid')
    def _compute_is_sales(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_hardware_sales', raise_if_not_found=False)
        for rec in self:
            rec.is_sales = bool(group and self.env.user in group.users)

    @api.depends_context('uid')
    def _compute_is_maintenance(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_hardware_maintenance', raise_if_not_found=False)
        for rec in self:
            rec.is_maintenance = bool(group and self.env.user in group.users)

    @api.depends_context('uid')
    def _compute_is_finance(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_cloud_finance', raise_if_not_found=False)
        for rec in self:
            rec.is_finance = bool(group and self.env.user in group.users)

    @api.depends_context('uid')
    def _compute_is_hardware_manager(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_hardware_manager', raise_if_not_found=False)
        for rec in self:
            rec.is_hardware_manager = bool(group and self.env.user in group.users)

    @api.depends_context('uid')
    def _compute_is_dceo(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_ceo', raise_if_not_found=False)
        for rec in self:
            rec.is_dceo = bool(group and self.env.user in group.users)

    @api.depends('stage_id.name', 'issue_type', 'assigned_user_id', 'formally_assigned', 'escalated', 'escalated_to_dceo')
    def _compute_action_visibility(self):
        for ticket in self:
            in_progress = ticket.stage_id.name == 'In Progress' if ticket.stage_id else False
            not_resolved = ticket.issue_fixed != 'yes'
            not_assigned = not ticket.assigned_user_id or not ticket.formally_assigned
            not_escalated = not (ticket.escalated or ticket.escalated_to_dceo)

            # Assign button visible only for Sales in In Progress for technical/financial
            ticket.can_assign = (
                in_progress and
                ticket.is_sales and
                not_assigned and
                not_escalated and
                ticket.issue_type in ('technical', 'financial')
            )

            # Escalate button only for management issues (or possibly others later)
            ticket.can_escalate = (
                in_progress and
                ticket.is_sales and
                ticket.issue_type == 'management' and
                not_escalated
            )

    @api.depends('stage_id.name', 'assigned_user_id', 'formally_assigned', 'escalated', 'escalated_to_dceo')
    def _compute_badges(self):
        for t in self:
            in_progress = t.stage_id.name == 'In Progress' if t.stage_id else False

            t.assigned_badge_visible = (
                in_progress and
                t.assigned_user_id and
                t.formally_assigned and
                not (t.escalated or t.escalated_to_dceo)
            )

            t.escalated_manager_badge_visible = in_progress and t.escalated
            t.escalated_dceo_badge_visible = in_progress and t.escalated_to_dceo

    @api.depends('stage_id.name', 'assigned_user_id', 'escalated', 'escalated_to_dceo')
    def _compute_issue_fixed_visible(self):
        for ticket in self:
            in_progress = ticket.stage_id.name == 'In Progress' if ticket.stage_id else False
            user = ticket.env.user

            visible = False

            if in_progress:
                # Sales can mark resolved if still not assigned/escalated
                if ticket.is_sales and not ticket.assigned_user_id and not (ticket.escalated or ticket.escalated_to_dceo):
                    visible = True

                # Assigned person
                if ticket.assigned_user_id == user:
                    visible = True

                # Manager / DCEO after escalation
                if (ticket.escalated and ticket.is_hardware_manager) or \
                   (ticket.escalated_to_dceo and ticket.is_dceo):
                    visible = True

            ticket.issue_fixed_visible = visible

    # ─── CREATE ────────────────────────────────────────────────────────────────

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('ticket.helpdesk.hardware') or _('New')

        if 'stage_id' not in vals:
            draft_stage = self.env.ref('odoo_website_helpdesk.stage_draft', raise_if_not_found=False)
            if draft_stage:
                vals['stage_id'] = draft_stage.id

        ticket = super().create(vals)

        # Subscribe customer for portal chatter
        if ticket.customer_id:
            ticket.message_subscribe(partner_ids=[ticket.customer_id.id])

        # Auto-assign to Sales Team
        sales_group = self.env.ref('odoo_website_helpdesk.helpdesk_hardware_sales', raise_if_not_found=False)
        assigned_user = False
        if sales_group and sales_group.users:
            assigned_user = sales_group.users[0]  # Simple round-robin or first available

        if assigned_user:
            ticket.with_context(auto_assign_on_create=True).write({
                'assigned_user_id': assigned_user.id,
                'formally_assigned': False,
            })

            ticket._send_notification(
                title="New Hardware Support Ticket",
                message=f"New ticket {ticket.name}\nSubject: {ticket.subject}\nType: {dict(ticket._fields['issue_type'].selection).get(ticket.issue_type)}\nCustomer: {ticket.customer_name or ticket.customer_id.name}",
                user_ids=[assigned_user]
            )
        
        # If no sales user found, maybe notify admin or just leave unassigned? 
        # Existing code notified entire group. Modified to notify assignee if assigned.
        # If not assigned, fallback to notifying group?
        elif sales_group and sales_group.users:
             ticket._send_notification(
                title="New Hardware Support Ticket (Unassigned)",
                message=f"New ticket {ticket.name} created but could not be auto-assigned.",
                user_ids=sales_group.users
            )

        # Trigger External Sync
        ticket._create_or_update_external_hardware()

        return ticket

    # ─── NOTIFICATIONS ─────────────────────────────────────────────────────────

    def _send_notification(self, title, message, user_ids=None):
        """Simple notification helper - similar to cloud"""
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

    def write(self, vals):
        old_assignee = {t.id: t.assigned_user_id.id for t in self}

        res = super().write(vals)

        # Assignment notification (only manual assignment)
        if 'assigned_user_id' in vals:
            for ticket in self:
                new = ticket.assigned_user_id
                old_id = old_assignee.get(ticket.id)
                if new and new.id != old_id:
                    ticket._send_notification(
                        title="Hardware Ticket Assigned to You",
                        message=f"Ticket {ticket.name} ({ticket.issue_type}) has been assigned to you.\nSubject: {ticket.subject or 'No subject'}",
                        user_ids=[new]
                    )

        # Escalation notifications
        if vals.get('escalated'):
            manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_hardware_manager', raise_if_not_found=False)
            if manager_group and manager_group.users:
                self._send_notification(
                    title="Hardware Ticket Escalated to Manager",
                    message=f"Ticket {self.name} has been escalated.\nSubject: {self.subject}\nReason: {self.reason or 'Not specified'}",
                    user_ids=manager_group.users
                )

        if vals.get('escalated_to_dceo'):
            dceo_group = self.env.ref('odoo_website_helpdesk.helpdesk_ceo', raise_if_not_found=False)
            if dceo_group and dceo_group.users:
                self._send_notification(
                    title="Hardware Ticket Escalated to D/CEO",
                    message=f"Ticket {self.name} has been escalated to D/CEO.\nReason: {self.reason or 'Not specified'}",
                    user_ids=dceo_group.users
                )

        # External Sync Trigger
        # Check if we should sync (avoid double sync during creation if managed via context)
        if not self.env.context.get('auto_assign_on_create'):
             if any(k in vals for k in ['assigned_user_id', 'issue_fixed', 'stage_id', 'description', 'subject', 'escalated']):
                 for ticket in self:
                     ticket._create_or_update_external_hardware()

        return res

    # ─── BUTTON ACTIONS ────────────────────────────────────────────────────────

    def action_assign_wizard(self):
        self.ensure_one()
        return {
            'name': _('Assign Hardware Ticket'),
            'type': 'ir.actions.act_window',
            'res_model': 'hardware.assign.ticket.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id},
        }

    def action_escalate_wizard(self):
        self.ensure_one()
        return {
            'name': _('Escalate Hardware Ticket'),
            'type': 'ir.actions.act_window',
            'res_model': 'hardware.escalate.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id},
        }
    def action_escalate_to_ceo_wizard(self):
        return {
            'name': 'Escalate to CEO',
            'type': 'ir.actions.act_window',
            'res_model': 'hardware.escalate.ceo.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id},
        }

    def action_mark_resolved(self):
        self.ensure_one()

        done_stage = self.env['ticket.stage'].search([('name', '=', 'Done')], limit=1)
        if not done_stage:
            done_stage = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)

        if not done_stage:
            raise ValidationError(_("No 'Done' or closing stage configured."))

        self.write({
            'issue_fixed': 'yes',
            'stage_id': done_stage.id,
        })

        self.message_post(
            body=_("Ticket marked as resolved by %s") % self.env.user.name,
            subject=_("Resolved")
        )

        return {'type': 'ir.actions.client', 'tag': 'reload'}

    # ─── REPORTING ─────────────────────────────────────────────────────────────

    def _get_report_data(self):
        """Helper to pass data from context to report template"""
        return self.env.context.get('report_data', {})

    @api.model
    def action_print_dashboard_report(self, period, date_from=None, date_to=None, stage_id=False):
        domain = []

        if period == 'custom':
            if not date_from or not date_to:
                raise ValidationError(_("Please select both From and To dates for custom period."))
            domain += [
                ('create_date', '>=', date_from),
                ('create_date', '<=', f"{date_to} 23:59:59"),
            ]
        elif period != 'all' and period.isdigit():
            days = int(period)
            date_from_obj = fields.Date.today() - timedelta(days=days)
            domain += [('create_date', '>=', date_from_obj)]

        if stage_id:
            domain += [('stage_id', '=', int(stage_id))]

        tickets = self.search(domain, order='create_date desc')

        period_label = {
            '7': 'Last 7 Days',
            '30': 'Last 30 Days',
            '90': 'Last 3 Months',
            '365': 'Last Year',
            'custom': f'From {date_from} to {date_to}',
            'all': 'All Time',
        }.get(period, 'Selected Period')

        return {
            'type': 'ir.actions.report',
            'report_name': 'odoo_website_helpdesk.report_ticket_helpdesk_hardware_template',
            'model': 'ticket.helpdesk.hardware',
            'report_type': 'qweb-pdf',
            'context': {
                'report_data': {
                    'ticket_ids': tickets.ids,
                    'period': period,
                    'date_from': date_from,
                    'date_to': date_to,
                    'period_label': period_label,
                    'total_tickets': len(tickets),
                }
            },
            'datas': {'ids': tickets.ids}
        }

    # ─── EXTERNAL INTEGRATION ──────────────────────────────────────────────────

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
            if internal_group_id: groups_to_add.append(internal_group_id)
            if project_group_id: groups_to_add.append(project_group_id)

            # 1. Search
            ext_user_ids = models.execute_kw(db, uid, password, 'res.users', 'search', [[['login', '=', email]]])
            
            if ext_user_ids:
                # Update existing
                ext_user_id = ext_user_ids[0]
                if groups_to_add:
                    group_cmds = [(4, gid) for gid in groups_to_add]
                    try:
                        models.execute_kw(db, uid, password, 'res.users', 'write', [[ext_user_id], {'groups_id': group_cmds}])
                    except Exception:
                        pass
                return ext_user_id
            
            # 2. Create if missing
            _logger.info(f"External user not found for {email}. Creating...")
            user_vals = {
                'name': local_user.name,
                'login': email,
                'email': email,
                'password': 'password123',
                'groups_id': [(6, 0, groups_to_add)] if groups_to_add else [],
                'company_id': 1,
            }
            new_user_id = models.execute_kw(db, uid, password, 'res.users', 'create', [user_vals])
            return new_user_id
        except Exception as e:
            _logger.error("Failed to ensure external user: %s", str(e))
            return False

    def _create_or_update_external_hardware(self):
        """
        Trigger asynchronous synchronization for Hardware Support.
        Syncs Task, CRM Lead, and Sales Order.
        """
        self.ensure_one()
        
        # Prepare Product Data for Sales Order
        product_data = []
        for p in self.hardware_product_ids:
            product_data.append({
                'name': p.name,
                'default_code': p.default_code, # To match on remote
                'quantity': 1, # Default
                'price_unit': p.lst_price,
            })

        data = {
            'ticket_id': self.id,
            'subject': self.subject or self.name,
            'description': self.description or '',
            'issue_fixed': self.issue_fixed,
            'assigned_user_id': self.assigned_user_id.id,
            'assigned_user_login': self.assigned_user_id.login if self.assigned_user_id else False,
            'customer_email': self.email or self.customer_id.email,
            'customer_name': self.customer_name or self.customer_id.name,
            'customer_phone': self.phone or self.customer_id.phone,
            'external_task_id': self.external_task_id,
            'external_crm_id': self.external_crm_id,
            'external_sale_id': self.external_sale_id,
            'products': product_data,
            'db_name': self.env.cr.dbname,
        }

        thread = threading.Thread(target=self._sync_external_hardware_worker, args=(data,))
        thread.start()

    def _sync_external_hardware_worker(self, data):
        """
        Worker method for Hardware Sync.
        """
        db_registry = registry(data['db_name'])
        with db_registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            
            try:
                # 1. Credentials & Auth
                ICP = env['ir.config_parameter'].sudo()
                url = ICP.get_param('odoo_website_helpdesk.external_project_url')
                db = ICP.get_param('odoo_website_helpdesk.external_project_db')
                username = ICP.get_param('odoo_website_helpdesk.external_project_user')
                password = ICP.get_param('odoo_website_helpdesk.external_project_password')
                
                if not all([url, db, username, password]):
                    return

                common = xmlrpc.client.ServerProxy('{}/xmlrpc/2/common'.format(url))
                uid = common.authenticate(db, username, password, {})
                if not uid: return 

                models = xmlrpc.client.ServerProxy('{}/xmlrpc/2/object'.format(url))

                # 2. Resolve Project (Hardware Support)
                project_name = 'Hardware Support'
                project_ids = models.execute_kw(db, uid, password, 'project.project', 'search', [[['name', '=', project_name]]])
                if project_ids:
                    project_id = project_ids[0]
                    # Ensure visibility
                    try:
                        models.execute_kw(db, uid, password, 'project.project', 'write', [[project_id], {'privacy_visibility': 'employees'}])
                    except: pass
                else:
                    project_id = models.execute_kw(db, uid, password, 'project.project', 'create', [{
                        'name': project_name,
                        'privacy_visibility': 'employees'
                    }])

                # 3. Resolve Assignee
                assignee_ids = []
                if data.get('assigned_user_id') and data.get('assigned_user_login'):
                    TicketModel = env['ticket.helpdesk.hardware']
                    local_user = env['res.users'].browse(data['assigned_user_id'])
                    if local_user.exists():
                        ext_user_id = TicketModel._ensure_external_user(models, db, uid, password, local_user)
                        if ext_user_id:
                            assignee_ids = [ext_user_id]

                # 4. Create/Update Task
                target_stage_name = 'Done' if data.get('issue_fixed') == 'yes' else 'In Progress'
                stage_ids = models.execute_kw(db, uid, password, 'project.task.type', 'search', [[['name', '=', target_stage_name], ['project_ids', 'in', [project_id]]]])
                stage_id = stage_ids[0] if stage_ids else False
                
                task_vals = {
                    'name': data['subject'],
                    'project_id': project_id,
                    'description': data['description'],
                }
                if assignee_ids: task_vals['user_ids'] = [(6, 0, assignee_ids)]
                if stage_id: task_vals['stage_id'] = stage_id

                new_task_id = False
                if data.get('external_task_id'):
                     models.execute_kw(db, uid, password, 'project.task', 'write', [[data['external_task_id']], task_vals])
                else:
                    new_task_id = models.execute_kw(db, uid, password, 'project.task', 'create', [task_vals])

                # 5. Connect to Partner (Customer)
                partner_id = False
                if data.get('customer_email'):
                    partner_ids = models.execute_kw(db, uid, password, 'res.partner', 'search', [[['email', '=', data['customer_email']]]])
                    if partner_ids:
                        partner_id = partner_ids[0]
                
                if not partner_id and data.get('customer_name'):
                    # Create Partner if not found
                    partner_id = models.execute_kw(db, uid, password, 'res.partner', 'create', [{
                        'name': data['customer_name'],
                        'email': data.get('customer_email'),
                        'phone': data.get('customer_phone')
                    }])

                # 6. CRM Opportunity (Only create if new)
                new_crm_id = False
                if not data.get('external_crm_id') and partner_id:
                    crm_vals = {
                        'name': data['subject'],
                        'partner_id': partner_id,
                        'description': data['description'],
                        'type': 'opportunity',
                        'user_id': assignee_ids[0] if assignee_ids else False
                    }
                    new_crm_id = models.execute_kw(db, uid, password, 'crm.lead', 'create', [crm_vals])

                # 7. Sales Order (Only create if new and products exist)
                new_sale_id = False
                if not data.get('external_sale_id') and partner_id and data.get('products'):
                    # Find products on remote by default_code or name
                    order_lines = []
                    for p in data['products']:
                        # Try finding by code
                        p_id = False
                        if p.get('default_code'):
                            p_ids = models.execute_kw(db, uid, password, 'product.product', 'search', [[['default_code', '=', p['default_code']]]])
                            if p_ids: p_id = p_ids[0]
                        
                        if not p_id:
                             # Try by name
                             p_ids = models.execute_kw(db, uid, password, 'product.product', 'search', [[['name', '=', p['name']]]])
                             if p_ids: p_id = p_ids[0]
                        
                        if p_id:
                            order_lines.append((0, 0, {
                                'product_id': p_id,
                                'product_uom_qty': p['quantity'],
                                'price_unit': p['price_unit']
                            }))
                    
                    if order_lines:
                        so_vals = {
                            'partner_id': partner_id,
                            'order_line': order_lines,
                            'client_order_ref': data['subject'],
                            'user_id': assignee_ids[0] if assignee_ids else False
                        }
                        if new_crm_id:
                            so_vals['opportunity_id'] = new_crm_id
                            
                        new_sale_id = models.execute_kw(db, uid, password, 'sale.order', 'create', [so_vals])

                # 8. Write back results
                result = {}
                if new_task_id: result['external_task_id'] = new_task_id
                if new_crm_id: result['external_crm_id'] = new_crm_id
                if new_sale_id: result['external_sale_id'] = new_sale_id
                
                if result:
                    Ticket = env['ticket.helpdesk.hardware']
                    ticket = Ticket.browse(data['ticket_id'])
                    
                    # Retry logic
                    found = False
                    for i in range(5):
                        if ticket.exists():
                            found = True
                            break
                        time.sleep(1)
                        ticket = Ticket.browse(data['ticket_id'])
                    
                    if found:
                        ticket.write(result)
                        cr.commit()
                        _logger.info(f"Updated Hardware Ticket {data['ticket_id']} with external IDs: {result}")

            except Exception as e:
                _logger.error(f"Hardware Sync Failed: {e}")
                cr.rollback()