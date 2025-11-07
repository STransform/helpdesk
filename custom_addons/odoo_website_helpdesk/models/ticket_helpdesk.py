from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from datetime import datetime, timedelta
import pytz
import logging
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
        store=True,#added store=true because of search  and non-stored computed fields cannot be used in search queries
        help='Team Leader Name')
    category_id = fields.Many2one(
    'helpdesk.category',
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
        compute='_compute_resolved_by',
        store=True,
        help='User who marked Issue Fixed = Yes'
    )
    period = fields.Selection([
        ('7', 'Last 7 days'),
        ('30', 'Last 30 days'),
        ('90', 'Last 3 months'),
        ('365', 'Last year'),
        ('custom', 'Custom')
    ], string='Quick Period', default='30')

    date_from = fields.Date(string='From Date')
    date_to   = fields.Date(string='To Date', default=fields.Date.today)
    issue_fixed = fields.Selection([
                ('yes', 'Yes'),
                ('no', 'No'),
            ], string='Issue Fixed?', default='no', tracking=True,
            help='Indicate if the ticket issue has the issue fixed.')
    issue_fixed_visible = fields.Boolean(
            compute='_compute_issue_fixed_visible',
            store=False
        )
    
    SEVERITY = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
    ]

    severity = fields.Selection(
        selection=SEVERITY,
        string='Severity',
        default='medium',
        required=True,
        tracking=True,
        help="Severity of the issue. Used to color-code Kanban cards."
    )
    escalated = fields.Boolean(
                string="Escalated",
                default=False,
                help="True when the ticket has been escalated to Technical Support."
            )
    report_stage_id = fields.Many2one(
            'ticket.stage', string='Stage',
            help='Filter the report by a specific stage (or leave empty for all).'
        )
    is_assignee = fields.Boolean(
        string="Is Current Assignee",
        compute='_compute_is_assignee',
        search='_search_is_assignee',
    )
    @api.depends('assigned_user_id', 'stage_id', 'issue_fixed')
    def _compute_is_assignee(self):
        """Set the flag for the Kanban view."""
        for rec in self:
            rec.is_assignee = (
                rec.assigned_user_id and
                rec.assigned_user_id.id == self.env.uid and
                rec.stage_id and
                rec.stage_id.name == 'In Progress' and
                rec.issue_fixed != 'yes'
            )
    def _search_is_assignee(self, operator, value):
        """Allow search (optional – not used in Kanban)."""
        if operator in ('=', '!=') and value in (True, False):
            op = '==' if operator == '=' else '!='
            return [
                '&', '&', '&',
                ('assigned_user_id', op, self.env.uid),
                ('stage_id.name', '=', 'In Progress'),
                ('issue_fixed', '!=', 'yes')
            ]
        return [('id', '=', False)]
    
    @api.depends('message_ids.tracking_value_ids')
    def _compute_resolved_by(self):
        # SKIP IF WE'RE IN THE MIDDLE OF toggle_issue_fixed
        if self.env.context.get('skip_resolved_by_compute'):
            return

        Tracking = self.env['mail.tracking.value']
        for ticket in self:
            tracking = Tracking.search([
                ('mail_message_id.model', '=', 'ticket.helpdesk'),
                ('mail_message_id.res_id', '=', ticket.id),
                ('field_id.name', '=', 'issue_fixed'),
                ('new_value_char', '=', 'Yes')
            ], order='id desc', limit=1)

            if tracking and tracking.mail_message_id.author_id:
                ticket.resolved_by = tracking.mail_message_id.author_id.id
            else:
                ticket.resolved_by = False


    @api.depends('stage_id', 'category_id')
    def _compute_issue_fixed_visible(self):
        done_stage_names = {'Done', 'Closed'}          # <-- add the closing stages
        for rec in self:
            is_tech = rec.category_id.code == 'TECH'
            in_progress = rec.stage_id.name == 'In Progress'
            is_done_or_closed = rec.stage_id.name in done_stage_names
            rec.issue_fixed_visible = is_tech and (in_progress or is_done_or_closed)
            
    @api.onchange('issue_fixed')
    def _onchange_issue_fixed(self):
        """Auto-move to Done stage in form view when Issue Fixed = Yes"""
        if self.category_id.code != 'TECH' or self.issue_fixed != 'yes':
            return

        done_stage = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)
        if not done_stage:
            done_stage = self.env['ticket.stage'].search([('name', 'in', ('Done', 'Closed', 'Resolved'))], limit=1)

        if done_stage:
            self.stage_id = done_stage
            # DO NOT post message or escalate here
    def _escalate_to_team_leader(self):
        """Escalate ticket to team leader. Fallback to any Technical Support user."""
        self.ensure_one()

        leader = False

        # 1. Preferred: team leader from team_id
        if self.team_id and self.team_id.team_lead_id:
            leader = self.team_id.team_lead_id
        else:
            # 2. Fallback: any user in Technical Support group
            leader = self.env['res.users'].sudo().search([
                ('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_team_leader').id)
            ], limit=1)

        if not leader:
            raise ValidationError(
                _("Cannot escalate: No team leader defined and no user in 'Technical Support' group.")
            )

        # Reassign + mark as escalated
        self.assigned_user_id = leader
        self.escalated = True
    @api.model
    def ensure_core_categories_exist(self):
        categories = [
            {'name': 'Technical', 'code': 'TECH'},
            {'name': 'Admin',     'code': 'ADMIN'},
        ]

        for vals in categories:
            category = self.sudo().search([('code', '=', vals['code'])], limit=1)
            if not category:
                self.sudo().create(vals)
            else:
                category.sudo().write({'name': vals['name']})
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
    @api.model
    def _get_done_stage(self):
        """Return the stage that is marked as closing_stage = True."""
        return self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)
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
    
    def toggle_issue_fixed(self):
        """Smart Toggle v3:
        - Default: OFF (neutral)
        - Click → Yes → Done
        - Click → No → ESCALATE (only if assignee actively chooses No)"""
        
        done_stage = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)
        if not done_stage:
            done_stage = self.env['ticket.stage'].search([('name', 'in', ('Done', 'Closed', 'Resolved'))], limit=1)

        for ticket in self:
            old_value = ticket.issue_fixed  # False or 'yes' or 'no'
            # Toggle: False/'no' → 'yes', 'yes' → 'no'
            new_value = 'yes' if old_value in (False, 'no') else 'no'
            vals = {'issue_fixed': new_value}

            # AUTO DONE WHEN YES
            if new_value == 'yes' and ticket.category_id.code == 'TECH' and done_stage:
                vals['stage_id'] = done_stage.id

            # ESCALATE ONLY WHEN ASSIGNEE ACTIVELY SETS TO 'no'
            if new_value == 'no' and ticket.category_id.code == 'TECH' and self.env.user == ticket.assigned_user_id:
                if old_value != 'no':  # ← GENIUS LINE: only escalate on real "No", not default
                    ticket._escalate_to_team_leader()

            # Silent & safe write
            ticket.with_context(
                tracking_disable=False,
                mail_create_nolog=True,
                mail_create_nosubscribe=True,
                skip_resolved_by_compute=True
            ).write(vals)
    def escalate_ticket(self):
        """Escalate ticket to team leader – visible only to the current assignee."""
        self.ensure_one()

        # Find team leader (same logic as before)
        leader = self.team_id.team_lead_id if self.team_id and self.team_id.team_lead_id else False
        if not leader:
            leader = self.env['res.users'].sudo().search([
                ('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_team_leader').id)
            ], limit=1)

        if not leader:
            raise ValidationError(
                _("Cannot escalate: No team leader defined and no user in 'Technical Support' group.")
            )

        # Reassign + mark as escalated (NO message_post)
        self.write({
            'assigned_user_id': leader.id,
            'escalated': True,
        })    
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
        for rec in self:
            # 1. Stage change protection
            if 'stage_id' in vals:
                old_stage = rec.stage_id
                new_stage = self.env['ticket.stage'].browse(vals['stage_id'])
                if old_stage.name == 'In Progress' and new_stage.name in ('Done', 'Closed'):
                    if rec.category_id.code == 'TECH':
                        if rec.issue_fixed != 'yes' and vals.get('issue_fixed') != 'yes':
                            raise ValidationError(_("Tickets can only be moved to Done after they are resolved."))
                        # if not self.env.user.has_group('odoo_website_helpdesk.helpdesk_team_leader'):
                        #     raise ValidationError(
                        #         _("Only Technical Support can move tickets from In Progress to Done or Closed.")
                        #     )

            # 2. ESCALATION: when issue_fixed = 'no' by assignee
            if 'issue_fixed' in vals and vals['issue_fixed'] == 'no':
                if rec.category_id.code == 'TECH' and self.env.user == rec.assigned_user_id:
                    rec._escalate_to_team_leader()

            # 3. MESSAGE: when issue_fixed = 'yes' by team leader
            if 'issue_fixed' in vals and vals['issue_fixed'] == 'yes':
                if rec.category_id.code == 'TECH' and self.env.user.has_group('odoo_website_helpdesk.helpdesk_team_leader'):
                    rec.message_post(
                        body=_("Issue marked as fixed by Technical Support."),
                        subtype_xmlid='mail.mt_comment'
                    )
            if 'stage_id' in vals and rec.issue_fixed == 'yes':
                new_stage = self.env['ticket.stage'].browse(vals['stage_id'])
                if rec.stage_id.closing_stage and not new_stage.closing_stage:
                    raise ValidationError(_(
                        "Cannot move a resolved ticket out of Done/Closed stage. "
                        "Set 'Issue Fixed' to 'No' first."
                    ))
        res = super().write(vals)
        if 'assigned_user_id' in vals:
            self.flush_recordset(['assigned_user_id'])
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
    def search(self, args, offset=0, limit=None, order=None, count=False):
        """Add view-specific domains, then let record rules filter the rest."""
        args = args or []

        view_filter = self.env.context.get('view_mode_filter')

        if view_filter == 'my_tickets':
            args = ['&', ('assigned_user_id', '=', self.env.uid)] + args

        elif view_filter == 'assigned_cities':
            args = ['&',
                    ('location_id', 'in', self.env.user.assigned_city_ids.ids),
                    ('assigned_user_id', '!=', self.env.uid)
                ] + args

        # 'all_tickets' → **do nothing** – record rule already limits to my tickets + my cities
        # (no extra domain)

        if count:
            return super().search_count(args)
        return super().search(args, offset=offset, limit=limit, order=order)

    def action_open_assign_wizard(self):
        self.ensure_one()
        if self.issue_fixed_visible and self.issue_fixed == 'yes':
            raise ValidationError(_("Cannot re-assign a resolved ticket."))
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
    def _build_chart_config(self, labels, values, chart_type, title):
        """Return a Chart.js config ready for the JS renderer."""
        base = {
            "labels": labels,
            "datasets": [{
                "label": title,
                "data": values,
            }]
        }

        # ----- colours (same palette for every type) -----
        colors = [
            '#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0',
            '#9966FF', '#FF9F40', '#C9CBCF', '#8AC249',
            '#F6C85F', '#6F98E2'
        ]
        # repeat if we have more slices than colours
        base["datasets"][0]["backgroundColor"] = colors[:len(values)]
        if chart_type != 'pie':
            base["datasets"][0]["borderColor"] = colors[:len(values)]
            base["datasets"][0]["borderWidth"] = 2

        # ----- type-specific options -----
        if chart_type == 'pie':
            pass
        elif chart_type == 'bar':
            base["datasets"][0]["backgroundColor"] = colors[:len(values)]
        elif chart_type == 'line':
            base["datasets"][0]["fill"] = False
            base["datasets"][0]["tension"] = 0.1
            base["datasets"][0]["borderColor"] = '#36A2EB'   # single colour for line
            base["datasets"][0]["backgroundColor"] = '#36A2EB'

        return base
    @api.model
    def get_dashboard_data(self, date_start=None):
        """Dashboard – Officer charts now use the user who set issue_fixed='yes' (fallback to assignee)."""
        domain = []
        if date_start:
            try:
                date_start = datetime.strptime(date_start, '%Y-%m-%d')
                domain.append(('create_date', '>=', date_start))
            except ValueError:
                pass

        Ticket = self.sudo()

        # ------------------------------------------------------------------
        # 1. Basic counters
        # ------------------------------------------------------------------
        total_issues = Ticket.search_count(domain)
        resolved_domain = domain + [('stage_id.name', 'in', ['Done', 'Closed'])]
        resolved_issues = Ticket.search_count(resolved_domain)
        in_progress_issues = Ticket.search_count(domain + [('stage_id.name', '=', 'In Progress')])

        # ------------------------------------------------------------------
        # Helper: Chart.js config
        # ------------------------------------------------------------------
        def _build_chart(labels, values, chart_type, title):
            if not labels:
                labels = ["No data"]
                values = [0]
            base = {
                "labels": labels,
                "datasets": [{"label": title, "data": values}]
            }
            colors = ['#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0', '#9966FF',
                      '#FF9F40', '#C9CBCF', '#8AC249', '#F6C85F', '#6F98E2']
            bg = colors[:len(values)]
            base["datasets"][0]["backgroundColor"] = bg
            if chart_type != 'pie':
                base["datasets"][0]["borderColor"] = bg
                base["datasets"][0]["borderWidth"] = 2
            if chart_type == 'line':
                base["datasets"][0]["fill"] = False
                base["datasets"][0]["tension"] = 0.1
                base["datasets"][0]["borderColor"] = '#36A2EB'
                base["datasets"][0]["backgroundColor"] = '#36A2EB'
            return base

        # ------------------------------------------------------------------
        # 2. Issues by Location
        # ------------------------------------------------------------------
        loc_data = []
        for loc in self.env['ticket.location'].sudo().search([]):
            cnt = Ticket.search_count(domain + [('location_id', '=', loc.id)])
            if cnt:
                loc_data.append({'label': loc.name, 'value': cnt})

        loc_labels = [d['label'] for d in loc_data] or ["None"]
        loc_values = [d['value'] for d in loc_data] or [0]

        issue_locations_pie  = _build_chart(loc_labels, loc_values, 'pie',  'Issues by Location')
        issue_locations_bar  = _build_chart(loc_labels, loc_values, 'bar',  'Issues by Location')
        issue_locations_line = _build_chart(loc_labels, loc_values, 'line', 'Issues by Location')

        # ------------------------------------------------------------------
        # 3. Issues Resolved by Officer – FINAL LOGIC
        #    • Prefer stored `resolved_by` (user who clicked Yes)
        #    • Fallback to `assigned_user_id` if resolved_by is empty
        # ------------------------------------------------------------------
        officer_resolved_issues = []

        # Get all closed tickets
        closed_tickets = Ticket.search(resolved_domain)

        # Build map: user_id → {name, count}
        resolver_map = {}

        for t in closed_tickets:
            resolver = t.resolved_by or t.assigned_user_id
            if not resolver:
                continue
            uid = resolver.id
            resolver_map[uid] = resolver_map.get(uid, {'name': resolver.name, 'count': 0})
            resolver_map[uid]['count'] += 1

        # Convert to list for cards + charts
        for uid, data in resolver_map.items():
            officer_resolved_issues.append({
                'user_id': uid,
                'name': data['name'],
                'count': data['count'],
            })

        # Chart data
        off_labels = [o['name'] for o in officer_resolved_issues] or ["None"]
        off_values = [o['count'] for o in officer_resolved_issues] or [0]

        issue_resolved_by_officer_pie  = _build_chart(off_labels, off_values, 'pie',  'Issues Resolved by Officer')
        issue_resolved_by_officer_bar  = _build_chart(off_labels, off_values, 'bar',  'Issues Resolved by Officer')
        issue_resolved_by_officer_line = _build_chart(off_labels, off_values, 'line', 'Issues Resolved by Officer')

        # ------------------------------------------------------------------
        # Return
        # ------------------------------------------------------------------
        return {
            'total_issues': total_issues,
            'resolved_issues': resolved_issues,
            'in_progress_issues': in_progress_issues,
            'officer_resolved_issues': officer_resolved_issues,
            'issue_locations_pie': issue_locations_pie,
            'issue_locations_bar': issue_locations_bar,
            'issue_locations_line': issue_locations_line,
            'issue_resolved_by_officer_pie': issue_resolved_by_officer_pie,
            'issue_resolved_by_officer_bar': issue_resolved_by_officer_bar,
            'issue_resolved_by_officer_line': issue_resolved_by_officer_line,
        }
    @api.model
    def action_print_dashboard_report(self, period=None, date_from=None, date_to=None, stage_id=None):
        """
        Called from the dashboard → returns a PDF report action.
        NEW argument: stage_id (int or False)
        """
        period = period or '30'
        today  = fields.Date.today()

        # ---------- 1. Build the date range ----------
        if str(period) == 'custom':
            if not date_from or not date_to:
                raise UserError(_("Please select both From and To dates for Custom Range."))
            try:
                date_from = fields.Date.from_string(date_from)
                date_to   = fields.Date.from_string(date_to)
            except Exception:
                raise UserError(_("Invalid date format. Use YYYY-MM-DD."))
        else:
            try:
                days = int(period)
            except Exception:
                days = 30
            date_to   = today
            date_from = today - timedelta(days=days)

        if date_from > date_to:
            raise UserError(_("'From Date' cannot be after 'To Date'."))

        # ---------- 2. UTC-aware domain ----------
        tz_name = self.env.context.get('tz') or self.env.user.tz or 'UTC'
        local   = pytz.timezone(tz_name)

        start_dt = local.localize(datetime.combine(date_from, datetime.min.time()))
        end_dt   = local.localize(datetime.combine(date_to,   datetime.max.time()))

        domain = [
            ('create_date', '>=', start_dt.astimezone(pytz.UTC).replace(tzinfo=None)),
            ('create_date', '<=', end_dt.astimezone(pytz.UTC).replace(tzinfo=None)),
        ]

        # ---------- 3. Stage filter ----------
        if stage_id:
            domain.append(('stage_id', '=', int(stage_id)))

        tickets = self.sudo().search(domain)
        if not tickets:
            raise UserError(_("No tickets found for the selected period and stage."))

        # ---------- 4. Call the report ----------
        try:
            report = self.env.ref('odoo_website_helpdesk.action_report_ticket_helpdesk')
        except Exception:
            report = self.env['ir.actions.report'].sudo().search([('name', '=', 'Helpdesk Ticket Report')], limit=1)

        if not report:
            raise UserError(_('Report template not found. Please update the module or contact your administrator.'))

        report_data = {
            'tickets': tickets.ids,
            'date_from': date_from.strftime('%Y-%m-%d'),
            'date_to': date_to.strftime('%Y-%m-%d'),
            'period_label': dict(self._fields['period'].selection).get(period, 'Custom Range'),
            'stage_name': self.env['ticket.stage'].browse(stage_id).name if stage_id else 'All Statuses',
        }
    @api.model
    def action_print_dashboard_report(self, *args, **kwargs):
        """
        Generate PDF report from dashboard filters.
        Called via JS orm.call().
        """
        # === Extract from args OR kwargs OR context ===
        period = '30'
        date_from_str = None
        date_to_str = None

        return report.with_context(report_data=report_data).report_action(tickets, data=report_data)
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
        """Open the Assign Cities wizard for team leaders and managers."""
        return {
            'type': 'ir.actions.act_window',
            'name': 'Assign Cities',
            'res_model': 'assign.cities.wizard',
            'view_mode': 'form',
            'target': 'new',
            'view_id': self.env.ref('odoo_website_helpdesk.assign_cities_wizard_view_form').id,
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
        """Assign ticket with validation for fixed issues."""
        self.ensure_one()

        if not self.ticket_id:
            raise ValidationError(_("No ticket selected for assignment."))

        ticket = self.ticket_id
        if ticket.category_id.code == 'TECH' and ticket.issue_fixed == 'yes':
            raise ValidationError(_("Cannot assign or forward a ticket where the issue is already fixed."))

        new_user = self.assigned_user_id
        vals = {
            'assigned_user_id': new_user.id if new_user else False,
            'reason': self.reason or False,
        }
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
    def action_print_dashboard_report(self):
        """
        Generate PDF report with same filters as dashboard table.
        """
        period = self.env.context.get('period')
        date_from_str = self.env.context.get('date_from')
        date_to_str = self.env.context.get('date_to')