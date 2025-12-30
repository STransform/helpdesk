from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime, timedelta
from odoo.exceptions import ValidationError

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
    project_task_id = fields.Many2one('project.task', string='Related Task', readonly=True)
    
    # Visibility / Access Flags
    is_pm_manager = fields.Boolean(compute='_compute_is_pm_manager')
    is_scrum_master = fields.Boolean(compute='_compute_is_scrum_master')
    is_developer = fields.Boolean(compute='_compute_is_developer')
    
    can_assign_scrum = fields.Boolean(compute='_compute_action_visibility')
    can_assign_dev = fields.Boolean(compute='_compute_action_visibility')
    
    assigned_badge_visible = fields.Boolean(compute='_compute_assigned_badge_visible')

    @api.model
    def create(self, vals):
        if 'stage_id' not in vals:
            draft_stage = self.env.ref('odoo_website_helpdesk.stage_draft', raise_if_not_found=False)
            if draft_stage:
                vals['stage_id'] = draft_stage.id
        # Sequence
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('ticket.helpdesk.software') or _('New')
            
        return super(TicketHelpdeskSoftware, self).create(vals)

    @api.depends_context('uid')
    def _compute_is_pm_manager(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_software_manager', raise_if_not_found=False)
        for rec in self:
            rec.is_pm_manager = group and self.env.user in group.users

    @api.depends_context('uid')
    def _compute_is_scrum_master(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_software_scrum_master', raise_if_not_found=False)
        for rec in self:
            rec.is_scrum_master = group and self.env.user in group.users or rec.is_pm_manager # PM implies rights? Usually no, but for testing. Kept strict.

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
            
            # PM assigns Scrum Master (In House only?)
            # Requirement 4.1: PM moves from Draft -> In Progress, then Assigned Scrum Master.
            # So Action Assign Scrum is visible when In Progress + In House + No Scrum Master + is_pm_manager?
            # Or Draft -> In Progress is manual, then button appears.
            
            rec.can_assign_scrum = (
                rec.is_pm_manager and 
                rec.project_type == 'in_house' and 
                not rec.scrum_master_id and
                (is_draft or is_in_progress) # Allow in draft too to move it along? User saying "PM moves... then clicks Assign".
            )
            
            # Scrum Master assigns Developer
            rec.can_assign_dev = (
                (rec.is_scrum_master or rec.is_pm_manager) and
                rec.project_type == 'in_house' and
                rec.scrum_master_id and 
                not rec.developer_id and
                is_in_progress
            )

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
        # Auto create project task
        # Using advanced_project_management_system fields if necessary
        # Assuming project_id is set on ticket (inherited) or we pick a default
        
        project = self.project_id
        if not project:
            # Fallback or error? Let's try to find a default 'Software Support' project or pick one
            project = self.env['project.project'].search([('name', 'ilike', 'Support')], limit=1)
            
        vals = {
            'name': f"Fix: {self.name} - {self.subject}",
            'project_id': project.id if project else False,
            'user_ids': [(4, developer_id)],
            'description': self.description,
            'partner_id': self.customer_id.id,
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

    def action_reply_outsourced(self):
        # PM reply functionality (standard chatter, but maybe specific action?)
        # User says "PM responds using Reply button... Reply is sent via Email"
        # This is standard Odoo chatter.
        pass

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

    @api.model
    def get_software_portal_dashboard_data(self, filter_project_type=None):
        domain = []
        user = self.env.user
        
        # Dashboard Mode Logic
        dashboard_mode = 'portal'
        if user.has_group('odoo_website_helpdesk.helpdesk_software_manager'):
            dashboard_mode = 'manager' # Can see all, filter by project type
        elif user.has_group('odoo_website_helpdesk.helpdesk_software_scrum_master'):
            dashboard_mode = 'scrum_master' 
            # Reverting to "Assigned to Scrum Master" logic.
            domain = [('scrum_master_id', '=', user.id)]

        elif user.has_group('odoo_website_helpdesk.helpdesk_software_developer'):
            dashboard_mode = 'developer' # Assigned to me
        
        # Apply Filters
        if dashboard_mode == 'portal':
             domain = [('customer_id', '=', user.partner_id.id)]
        elif dashboard_mode == 'developer':
             domain = [('developer_id', '=', user.id)]
        # scrum_master handled above

        elif dashboard_mode == 'manager':
            if filter_project_type and filter_project_type != 'all':
                domain.append(('project_type', '=', filter_project_type))

        tickets = self.search(domain)
        
        # Metrics
        total_tickets = len(tickets)
        in_progress = len(tickets.filtered(lambda t: t.stage_id.name == 'In Progress'))
        resolved = len(tickets.filtered(lambda t: t.stage_id.name == 'Done')) # Assuming 'Done' is resolved
        closed = len(tickets.filtered(lambda t: t.stage_id.name == 'Closed'))

        # Charts Data
        # 1. By Project Type (Pie)
        by_project_type = {}
        for t in tickets:
            p_type = dict(self._fields['project_type'].selection).get(t.project_type) or 'Unknown'
            by_project_type[p_type] = by_project_type.get(p_type, 0) + 1
            
        # 2. By Stage (Bar)
        by_stage = {}
        for t in tickets:
            stage = t.stage_id.name or 'Undefined'
            by_stage[stage] = by_stage.get(stage, 0) + 1

        return {
            'total': total_tickets,
            'in_progress': in_progress,
            'resolved': resolved + closed, 
            
            'dashboard_mode': dashboard_mode,
            'current_filter': filter_project_type,
            
            'by_project_type': {
                'labels': list(by_project_type.keys()),
                'datasets': [{'data': list(by_project_type.values())}]
            },
            'by_stage': {
                'labels': list(by_stage.keys()),
                'datasets': [{'data': list(by_stage.values())}]
            }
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
    scrum_master_id = fields.Many2one('res.users', string='Scrum Master', required=True, domain=lambda self: [('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_software_scrum_master').id)])
    reason = fields.Text(string='Reason')

    def action_assign(self):
        self.ensure_one()
        self.ticket_id.write({
            'scrum_master_id': self.scrum_master_id.id,
            'reason': self.reason
        })
        # Move to In Progress if not already?
        in_progress = self.env.ref('odoo_website_helpdesk.stage_progress', raise_if_not_found=False)
        if in_progress and self.ticket_id.stage_id != in_progress:
            self.ticket_id.write({'stage_id': in_progress.id})
            
        return {'type': 'ir.actions.act_window_close'}


class SoftwareAssignDeveloperWizard(models.TransientModel):
    _name = 'software.assign.developer.wizard'
    _description = 'Assign Developer'

    ticket_id = fields.Many2one('ticket.helpdesk.software', required=True)
    developer_id = fields.Many2one('res.users', string='Developer', required=True, domain=lambda self: [('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_software_developer').id)])
    reason = fields.Text(string='Reason')

    def action_assign(self):
        self.ensure_one()
        self.ticket_id.write({
            'developer_id': self.developer_id.id,
            'assigned_user_id': self.developer_id.id, # Common field
            'reason': self.reason
        })
        self.ticket_id._create_task_for_developer(self.developer_id.id)
        return {'type': 'ir.actions.act_window_close'}

