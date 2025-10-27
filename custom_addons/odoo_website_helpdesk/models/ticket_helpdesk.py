from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, timedelta

PRIORITIES = [
    ('0', 'Very Low'),
    ('1', 'Low'),
    ('2', 'Normal'),
    ('3', 'High'),
    ('4', 'Very High'),
]
RATING = [
    ('0', 'Very Low'),
    ('1', 'Low'),
    ('2', 'Normal'),
    ('3', 'High'),
    ('4', 'Very High'),
    ('5', 'Extreme High')
]

class TicketHelpDesk(models.Model):
    """Helpdesk Ticket model"""
    _name = 'ticket.helpdesk'
    _description = 'Helpdesk Ticket'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    def _default_show_create_task(self):
        """Get default value for show_create_task"""
        return self.env['ir.config_parameter'].sudo().get_param(
            'odoo_website_helpdesk.show_create_task')

    def _default_show_category(self):
        """Get default value for show_category"""
        return self.env['ir.config_parameter'].sudo().get_param(
            'odoo_website_helpdesk.show_category')

    name = fields.Char(
        string='Name',
        default=lambda self: self.env['ir.sequence'].next_by_code('ticket.helpdesk') or _('New'),
        help='Ticket Name',
        required=True)
    customer_id = fields.Many2one(
        comodel_name='res.partner',
        string='Customer Name',
        help='Customer Name')
    customer_name = fields.Char(
        string='Customer Name',
        help='Customer Name')
    subject = fields.Text(
        string='Subject',
        required=True,
        help='Subject of the Ticket')
    description = fields.Text(
        string='Description',
        required=True,
        help='Description')
    email = fields.Char(
        string='Email',
        help='Email')
    phone = fields.Char(
        string='Phone',
        help='Contact Number')
    team_id = fields.Many2one(
        comodel_name='team.helpdesk',
        string='Helpdesk Team',
        help='Helpdesk Team Name')
    product_ids = fields.Many2many(
        comodel_name='product.template',
        string='Product',
        help='Product Name')
    project_id = fields.Many2one(
        comodel_name='project.project',
        string='Project',
        readonly=False,
        related='team_id.project_id',
        store=True,
        help='Project Name')
    priority = fields.Selection(
        selection=PRIORITIES,
        default='1',
        string='Priority',
        help='Priority of the Ticket')
    stage_id = fields.Many2one(
        comodel_name='ticket.stage',
        string='Stage',
        tracking=True,
        group_expand='_read_group_stage_ids',
        help='Stages')
    user_id = fields.Many2one(
        comodel_name='res.users',
        default=lambda self: self.env.user,
        check_company=True,
        index=True,
        tracking=True,
        string='User',
        help='Login User')
    cost = fields.Float(
        string='Cost per hour',
        help='Cost Per Unit')
    service_product_id = fields.Many2one(
        comodel_name='product.product',
        string='Service Product',
        help='Service Product',
        domain=[('type', '=', 'service')])
    create_date = fields.Datetime(
        string='Creation Date',
        help='Created date',
        readonly=True)
    start_date = fields.Datetime(
        string='Start Date',
        help='Start Date')
    end_date = fields.Datetime(
        string='End Date',
        help='End Date')
    public_ticket = fields.Boolean(
        string='Public Ticket',
        help='Public Ticket')
    invoice_ids = fields.Many2many(
        comodel_name='account.move',
        string='Invoices',
        help='Invoicing id')
    task_ids = fields.Many2many(
        comodel_name='project.task',
        string='Tasks',
        help='Task id')
    color = fields.Integer(
        string='Color',
        help='Color')
    replied_date = fields.Datetime(
        string='Replied Date',
        help='Replied Date')
    last_update_date = fields.Datetime(
        string='Last Update Date',
        help='Last Update Date')
    ticket_type_id = fields.Many2one(
        comodel_name='helpdesk.type',
        string='Ticket Type',
        help='Ticket Type')
    team_head_id = fields.Many2one(
        comodel_name='res.users',
        string='Team Leader',
        compute='_compute_team_head_id',
        help='Team Leader Name')
    category_id = fields.Many2one(
        comodel_name='helpdesk.category',
        string='Category',
        help='Category')
    tags_ids = fields.Many2many(
        comodel_name='helpdesk.tag',
        string='Tags',
        help='Tags')
    assign_user = fields.Boolean(
        string='Assign User',
        default=False,
        help='Assign User')
    attachment_ids = fields.One2many(
        comodel_name='ir.attachment',
        inverse_name='res_id',
        string='Attachments',
        help='Attachment Line')
    assigned_user_id = fields.Many2one(
        'res.users',
        string='Assigned User',
        domain=lambda self: [('id', 'in', self.team_id.member_ids.ids)] if self.team_id else [('active', '=', True)]
    )
    merge_ticket_invisible = fields.Boolean(
        string='Merge Ticket',
        default=False,
        help='Merge Ticket Invisible or Not')
    merge_count = fields.Integer(
        string='Merge Count',
        help='Merged Tickets Count')
    active = fields.Boolean(
        string='Active',
        default=True,
        help='Active')
    show_create_task = fields.Boolean(
        string='Show Create Task',
        compute='_compute_show_create_task',
        default=_default_show_create_task,
        help='Show created task or not')
    create_task = fields.Boolean(
        string='Create Task',
        readonly=False,
        related='team_id.create_task',
        store=True,
        help='Create task or not')
    billable = fields.Boolean(
        string='Billable',
        default=False,
        help='Is billable or not')
    show_category = fields.Boolean(
        string='Show Category',
        compute='_compute_show_category',
        default=_default_show_category,
        help='Show category or not')
    customer_rating = fields.Selection(
        selection=RATING,
        string='Customer Rating',
        default='0',
        readonly=True)
    review = fields.Char(
        string='Review',
        readonly=True,
        help='Ticket review')
    kanban_state = fields.Selection(
        selection=[
            ('normal', 'Ready'),
            ('done', 'In Progress'),
            ('blocked', 'Blocked'),
        ],
        default='normal',
        string='Kanban State')
    location_id = fields.Many2one(
        comodel_name='ticket.location',
        string='Location',
        help='Location (Deprecated, use Assigned Cities on user level)')
    kit_type_id = fields.Many2one(
        comodel_name='ticket.kit.type',
        string='Kit Type',
        help='Kit Type')
    any_desk_address = fields.Char(
        string='Any Desk Address',
        help='Any Desk Address')
    kit_number = fields.Char(
        string='Kit Number',
        help='Kit Number')
    reason = fields.Text(
        string='Assignment Reason',
        help='Reason for ticket assignment',
        readonly=True,
        tracking=True
    )
    resolved_by = fields.Many2one(
        'res.users',
        string='Resolved By',
        readonly=True,
        help='User who resolved the ticket'
    )

    @api.onchange('team_id', 'team_head_id')
    def _onchange_team_id(self):
        """Update assigned_user_id domain based on team members"""
        li = self.team_id.member_ids.mapped('id')
        return {'domain': {'assigned_user_id': [('id', 'in', li)]}}

    @api.depends('team_id')
    def _compute_team_head_id(self):
        """Compute the team leader"""
        for record in self:
            record.team_head_id = record.team_id.team_lead_id.id

    @api.onchange('stage_id')
    def _onchange_stage_id(self):
        """Handle stage changes and send emails"""
        rec_id = self._origin.id
        data = self.env['ticket.helpdesk'].search([('id', '=', rec_id)])
        data.last_update_date = fields.Datetime.now()
        if self.stage_id.starting_stage:
            data.start_date = fields.Datetime.now()
        if self.stage_id.closing_stage or self.stage_id.cancel_stage:
            data.end_date = fields.Datetime.now()
        if self.stage_id.template_id:
            mail_template = self.stage_id.template_id
            mail_template.send_mail(self._origin.id, force_send=True)

    def assign_to_teamleader(self):
        """Assign ticket to team leader"""
        if self.team_id:
            self.team_head_id = self.team_id.team_lead_id.id
            mail_template = self.env.ref('odoo_website_helpdesk.odoo_website_helpdesk_assign')
            mail_template.sudo().write({
                'email_to': self.team_head_id.email,
                'subject': self.name
            })
            mail_template.sudo().send_mail(self.id, force_send=True)
        else:
            raise ValidationError("Please choose a Helpdesk Team")

    def _compute_show_category(self):
        """Compute show_category field"""
        show_category = self._default_show_category()
        for rec in self:
            rec.show_category = show_category

    def _compute_show_create_task(self):
        """Compute show_create_task field"""
        show_create_task = self._default_show_create_task()
        for record in self:
            record.show_create_task = show_create_task

    def auto_close_ticket(self):
        """Automatically close tickets after a set period"""
        auto_close = self.env['ir.config_parameter'].sudo().get_param('odoo_website_helpdesk.auto_close_ticket')
        if auto_close:
            no_of_days = self.env['ir.config_parameter'].sudo().get_param('odoo_website_helpdesk.no_of_days')
            records = self.env['ticket.helpdesk'].search([])
            for rec in records:
                days = (fields.Datetime.today() - rec.create_date).days
                if days >= int(no_of_days):
                    close_stage_id = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)
                    if close_stage_id:
                        rec.stage_id = close_stage_id

    def default_stage_id(self):
        """Return the default stage"""
        return self.env['ticket.stage'].search([('name', '=', 'Draft')], limit=1).id

    def _read_group_stage_ids(self, stages, domain):
        """Return stages for group expansion"""
        return self.env['ticket.stage'].search([])

    @api.model_create_multi
    def create(self, vals_list):
        """Create new tickets"""
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('ticket.helpdesk')
        return super().create(vals_list)

    def write(self, vals):
        """Update tickets and set resolved_by when moving to Done or Closed stage"""
        res = super().write(vals)
        for rec in self:
            if 'stage_id' in vals:
                stage = self.env['ticket.stage'].browse(vals['stage_id'])
                if stage.name in ['Done', 'Closed'] and not rec.resolved_by:
                    rec.resolved_by = self.env.user
        return res

    def action_create_invoice(self):
        """Create invoice based on ticket tasks"""
        tasks = self.env['project.task'].search([
            ('project_id', '=', self.project_id.id),
            ('ticket_id', '=', self.id),
            ('ticket_billed', '=', False)
        ])
        if not tasks:
            raise UserError('No Tasks to Bill')
        total = sum(task.effective_hours for task in tasks if task.effective_hours > 0)
        invoice_no = self.env['ir.sequence'].next_by_code('ticket.invoice')
        self.env['account.move'].create({
            'name': invoice_no,
            'move_type': 'out_invoice',
            'partner_id': self.customer_id.id,
            'ticket_id': self.id,
            'date': fields.Date.today(),
            'invoice_date': fields.Date.today(),
            'invoice_line_ids': [(0, 0, {
                'product_id': self.service_product_id.id,
                'name': self.service_product_id.name,
                'quantity': total,
                'product_uom_id': self.service_product_id.uom_id.id,
                'price_unit': self.cost,
                'account_id': self.service_product_id.categ_id.property_account_income_categ_id.id,
            })],
        })
        for task in tasks:
            task.ticket_billed = True
        return {
            'effect': {
                'fadeout': 'medium',
                'message': 'Billed Successfully!',
                'type': 'rainbow_man',
            }
        }

    def action_create_tasks(self):
        """Create a task for the ticket"""
        task_id = self.env['project.task'].create({
            'name': f"{self.name} - {self.subject}",
            'project_id': self.project_id.id,
            'company_id': self.env.company.id,
            'ticket_id': self.id,
        })
        self.write({'task_ids': [(4, task_id.id)]})
        return {
            'name': 'Tasks',
            'res_model': 'project.task',
            'view_id': False,
            'res_id': task_id.id,
            'view_mode': 'form',
            'type': 'ir.actions.act_window',
            'target': 'new',
        }

    def action_open_tasks(self):
        """View tasks associated with the ticket"""
        return {
            'name': 'Tasks',
            'domain': [('ticket_id', '=', self.id)],
            'res_model': 'project.task',
            'view_id': False,
            'view_mode': 'list,form',
            'type': 'ir.actions.act_window',
        }

    def action_open_invoices(self):
        """View invoices associated with the ticket"""
        return {
            'name': 'Invoice',
            'domain': [('ticket_id', '=', self.id)],
            'res_model': 'account.move',
            'view_id': False,
            'view_mode': 'list,form',
            'type': 'ir.actions.act_window',
        }

    def action_open_merged_tickets(self):
        """Open merged tickets list view"""
        ticket_ids = self.env['ticket.helpdesk'].search([('merged_ticket', '=', self.id)])
        helpdesk_ticket_ids = ticket_ids.mapped('name')
        help_ticket_records = self.env['ticket.helpdesk'].search([('name', 'in', helpdesk_ticket_ids)])
        return {
            'type': 'ir.actions.act_window',
            'name': 'Helpdesk Ticket',
            'view_mode': 'list,form',
            'res_model': 'ticket.helpdesk',
            'domain': [('id', 'in', help_ticket_records.ids)],
            'context': self.env.context,
        }

    def action_send_reply(self):
        """Open mail composer for sending a reply"""
        template_id = self.env['ir.config_parameter'].sudo().get_param('odoo_website_helpdesk.reply_template_id')
        template_id = self.env['mail.template'].browse(int(template_id)) if template_id else False
        return {
            'type': 'ir.actions.act_window',
            'name': 'Mail',
            'res_model': 'mail.compose.message',
            'view_mode': 'form',
            'target': 'new',
            'views': [[False, 'form']],
            'context': {
                'default_model': 'ticket.helpdesk',
                'default_res_ids': self.ids,
                'default_template_id': template_id.id if template_id else False
            }
        }

    @api.model
    def search(self, *args, **kwargs):
        search_args = args[0] if args else kwargs.get('args', [])
        offset = kwargs.get('offset', 0)
        limit = kwargs.get('limit', None)
        order = kwargs.get('order', None)
        count = kwargs.get('count', False)

        # Apply city-based filter for helpdesk users only for Assigned Cities action
        if (self.env.context.get('from_assigned_cities_action') and
            self.env.user.has_group('odoo_website_helpdesk.helpdesk_user') and
            not self.env.user.has_group('odoo_website_helpdesk.helpdesk_team_leader') and
            not self.env.user.has_group('odoo_website_helpdesk.helpdesk_manager')):
            assigned_city_ids = self.env.user.assigned_city_ids.ids
            if assigned_city_ids:
                search_args = ['|', ('location_id', 'in', assigned_city_ids), ('location_id', '=', False)] + search_args
            else:
                search_args = [('id', '=', False)]

        result = super().search(search_args, offset=offset, limit=limit, order=order)
        if count:
            return super().search_count(search_args)
        return result

    def action_open_assign_wizard(self):
        """Open wizard to assign ticket to another user"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Assign Ticket',
            'res_model': 'assign.ticket.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_ticket_id': self.id,
                'default_assigned_user_id': self.assigned_user_id.id,
            },
        }
    @api.model
    def get_dashboard_data(self, date_start=None):
        """Fetch dashboard statistics for tickets, bypassing record rules for aggregate data."""
        domain = []
        if date_start:
            try:
                date_start = datetime.strptime(date_start, '%Y-%m-%d')
                domain.append(('create_date', '>=', date_start))
            except ValueError:
                _logger.warning("Invalid date format for date_start: %s", date_start)
                pass

        # Use sudo() to bypass record rules
        ticket_model = self.sudo()

        # Total Issues Reported
        total_issues = ticket_model.search_count(domain)
        _logger.info("Total Issues: %s", total_issues)

        # Resolved Issues
        resolved_domain = domain + [('stage_id.name', 'in', ['Done', 'Closed'])]
        resolved_issues = ticket_model.search_count(resolved_domain)
        _logger.info("Resolved Issues: %s", resolved_issues)

        # Issues in Progress
        in_progress_domain = domain + [('stage_id.name', '=', 'In Progress')]
        in_progress_issues = ticket_model.search_count(in_progress_domain)
        _logger.info("In Progress Issues: %s", in_progress_issues)

        # Issues by Location (Pie, Bar, and Line Charts)
        location_data = []
        locations = self.env['ticket.location'].sudo().search([])
        for location in locations:
            count = ticket_model.search_count(domain + [('location_id', '=', location.id)])
            if count > 0:
                location_data.append({'label': location.name, 'value': count})
        _logger.info("Location Data: %s", location_data)

        # Pie Chart: Issues by Location
        issue_locations_pie = {
            'labels': [data['label'] for data in location_data],
            'datasets': [{
                'label': 'Issues by Location',
                'data': [data['value'] for data in location_data],
                'backgroundColor': ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0', '#9966FF', '#FF9F40']
            }]
        }
        _logger.info("Issues by Location (Pie): %s", issue_locations_pie)

        # Bar Chart: Issues by Location
        issue_locations_bar = {
            'labels': [data['label'] for data in location_data],
            'datasets': [{
                'label': 'Issues by Location',
                'data': [data['value'] for data in location_data],
                'backgroundColor': ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0', '#9966FF', '#FF9F40']
            }]
        }
        _logger.info("Issues by Location (Bar): %s", issue_locations_bar)

        # Line Chart: Issues by Location
        issue_locations_line = {
            'labels': [data['label'] for data in location_data],
            'datasets': [{
                'label': 'Issues by Location',
                'data': [data['value'] for data in location_data],
                'borderColor': '#36A2EB',
                'fill': False,
                'tension': 0.1
            }]
        }
        _logger.info("Issues by Location (Line): %s", issue_locations_line)

        return {
            'total_issues': total_issues,
            'resolved_issues': resolved_issues,
            'in_progress_issues': in_progress_issues,
            'issue_locations_pie': issue_locations_pie,
            'issue_locations_bar': issue_locations_bar,
            'issue_locations_line': issue_locations_line
        }

    @api.model
    def get_dashboard_data(self, date_start=None):
        """Fetch dashboard statistics for tickets, bypassing record rules for aggregate data."""
        domain = []
        if date_start:
            try:
                date_start = datetime.strptime(date_start, '%Y-%m-%d')
                domain.append(('create_date', '>=', date_start))
            except ValueError:
                pass

        # Use sudo() to bypass record rules for all users
        ticket_model = self.sudo()

        # Total Issues Reported
        total_issues = ticket_model.search_count(domain)

        # Resolved Issues (Done or Closed stages)
        resolved_domain = domain + [('stage_id.name', 'in', ['Done', 'Closed'])]
        resolved_issues = ticket_model.search_count(resolved_domain)

        # Issues in Progress
        in_progress_domain = domain + [('stage_id.name', '=', 'In Progress')]
        in_progress_issues = ticket_model.search_count(in_progress_domain)

        # Issues Resolved by Officer (for cards and charts, Done or Closed stages)
        resolved_by_officer = ticket_model.read_group(
            resolved_domain, 
            fields=['resolved_by'], 
            groupby=['resolved_by'], 
            lazy=False
        )
        officer_data = []
        officer_resolved_issues = []
        for group in resolved_by_officer:
            if group['resolved_by']:
                user_id = group['resolved_by'][0]
                user_name = group['resolved_by'][1]
                count = group['__count']
                if count > 0:
                    officer_data.append({'label': user_name, 'value': count})
                    officer_resolved_issues.append({'name': user_name, 'count': count, 'user_id': user_id})

        # Pie Chart: Issues by Location
        location_data = []
        locations = self.env['ticket.location'].sudo().search([])
        for location in locations:
            count = ticket_model.search_count(domain + [('location_id', '=', location.id)])
            if count > 0:
                location_data.append({'label': location.name, 'value': count})

        # Pie Chart: Issues by Location
        issue_locations_pie = {
            'labels': [data['label'] for data in location_data],
            'datasets': [{
                'label': 'Issues by Location',
                'data': [data['value'] for data in location_data],
                'backgroundColor': ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0', '#9966FF', '#FF9F40']
            }]
        }

        # Bar Chart: Issues by Location
        issue_locations_bar = {
            'labels': [data['label'] for data in location_data],
            'datasets': [{
                'label': 'Issues by Location',
                'data': [data['value'] for data in location_data],
                'backgroundColor': ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0', '#9966FF', '#FF9F40']
            }]
        }

        # Line Chart: Issues by Location
        issue_locations_line = {
            'labels': [data['label'] for data in location_data],
            'datasets': [{
                'label': 'Issues by Location',
                'data': [data['value'] for data in location_data],
                'borderColor': '#36A2EB',
                'fill': False,
                'tension': 0.1
            }]
        }

        # Pie Chart: Issues Resolved by Officer
        issue_resolved_by_officer_pie = {
            'labels': [data['label'] for data in officer_data],
            'datasets': [{
                'label': 'Issues Resolved by Officer',
                'data': [data['value'] for data in officer_data],
                'backgroundColor': ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0', '#9966FF', '#FF9F40']
            }]
        }

        # Bar Chart: Issues Resolved by Officer
        issue_resolved_by_officer_bar = {
            'labels': [data['label'] for data in officer_data],
            'datasets': [{
                'label': 'Issues Resolved by Officer',
                'data': [data['value'] for data in officer_data],
                'backgroundColor': ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0', '#9966FF', '#FF9F40']
            }]
        }

        # Line Chart: Issues Resolved by Officer
        issue_resolved_by_officer_line = {
            'labels': [data['label'] for data in officer_data],
            'datasets': [{
                'label': 'Issues Resolved by Officer',
                'data': [data['value'] for data in officer_data],
                'borderColor': '#36A2EB',
                'fill': False,
                'tension': 0.1
            }]
        }

        result = {
            'total_issues': total_issues,
            'resolved_issues': resolved_issues,
            'in_progress_issues': in_progress_issues,
            'officer_resolved_issues': officer_resolved_issues,
            'issue_locations_pie': issue_locations_pie,
            'issue_locations_bar': issue_locations_bar,
            'issue_locations_line': issue_locations_line,
            'issue_resolved_by_officer_pie': issue_resolved_by_officer_pie,
            'issue_resolved_by_officer_bar': issue_resolved_by_officer_bar,
            'issue_resolved_by_officer_line': issue_resolved_by_officer_line
        }
        return result

class ResUsers(models.Model):
    _inherit = 'res.users'

    assigned_city_ids = fields.Many2many(
        comodel_name='ticket.location',
        string='Assigned Cities',
        tracking=True,
        help='Cities assigned to this user for helpdesk tickets.'
    )

    @api.model
    def action_assign_cities(self):
        """Generate the action for Assign Cities with resolved group ID."""
        helpdesk_user_group = self.env.ref('odoo_website_helpdesk.helpdesk_user')
        return {
            'type': 'ir.actions.act_window',
            'name': 'Assign Cities',
            'res_model': 'res.users',
            'view_mode': 'list,form',
            'domain': [('groups_id', 'in', helpdesk_user_group.id)],
            'context': {'default_groups_id': [(4, helpdesk_user_group.id)]},
            'view_ids': [
                (5, 0, 0),
                (0, 0, {'view_mode': 'list', 'view_id': self.env.ref('odoo_website_helpdesk.assign_cities_view_list').id}),
                (0, 0, {'view_mode': 'form', 'view_id': self.env.ref('odoo_website_helpdesk.assign_cities_view_form').id}),
            ],
        }

class AssignCitiesWizard(models.TransientModel):
    _name = 'assign.cities.wizard'
    _description = 'Assign Cities to Users Wizard'

    user_ids = fields.Many2many(
        'res.users',
        string='Users',
        help='Select users to assign cities to.'
    )
    assigned_city_ids = fields.Many2many(
        comodel_name='ticket.location',
        string='Assigned Cities',
        required=True,
        tracking=True,
        help='Select cities to assign to the selected users.'
    )

    def action_assign_cities(self):
        """Assign selected cities to the selected users."""
        if not self.user_ids:
            raise UserError(_('Please select at least one user.'))
        if not self.assigned_city_ids:
            raise UserError(_('Please select at least one city.'))

        for user in self.user_ids:
            user.assigned_city_ids = [(6, 0, self.assigned_city_ids.ids)]

        return {'type': 'ir.actions.act_window_close'}

class AssignTicketWizard(models.TransientModel):
    _name = 'assign.ticket.wizard'
    _description = 'Assign Ticket Wizard'

    ticket_id = fields.Many2one(
        'ticket.helpdesk',
        string="Ticket",
        readonly=True,
        required=True
    )
    assigned_user_id = fields.Many2one(
        'res.users',
        string="Assign To",
        tracking=True,
        domain=lambda self: self._get_assigned_user_domain()
    )
    reason = fields.Text(string="Reason")

    def _get_assigned_user_domain(self):
        """Return domain for assigned_user_id based on the ticket's team members."""
        if self._context.get('active_id'):
            ticket = self.env['ticket.helpdesk'].browse(self._context['active_id'])
            if ticket.team_id:
                member_ids = ticket.team_id.member_ids.ids
                if member_ids:
                    return [('id', 'in', member_ids)]
        return [('active', '=', True)]

    @api.model
    def send_notification(self, message, user, title, model, res_id):
        """Send a notification to the assigned user."""
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    def action_assign_ticket(self):
        """Assign ticket to another user and write the reason to the ticket."""
        self.ensure_one()

        if not self.ticket_id:
            raise ValidationError(_("No ticket selected for assignment."))

        ticket = self.ticket_id
        new_user = self.assigned_user_id
        # Prepare values to update, including reason and tracking message
        vals = {
            'assigned_user_id': new_user.id if new_user else False,
            'reason': self.reason or False,
        }
        # Write the values and post a message in the chatter
        ticket.with_context(mail_track_log_only=True).write(vals)
        if self.reason:
            ticket.message_post(
                body=_("Ticket assigned to %s by %s. Reason: %s") % (
                    new_user.name if new_user else "Unassigned",
                    self.env.user.name,
                    self.reason
                ),
                message_type='notification'
            )
        if new_user:
            title = _("New Ticket Assigned")
            message = (
                f"A ticket '{ticket.name}' has been assigned to you.\n"
                f"Assigned by: {self.env.user.name}\n"
                f"Reason: {self.reason or 'No reason provided'}"
            )
            self.send_notification(message, new_user, title, model=ticket._name, res_id=ticket.id)

        return {'type': 'ir.actions.act_window_close'}