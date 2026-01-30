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
    _inherit = ['mail.thread', 'mail.activity.mixin', 'portal.mixin']
    _order = 'create_date DESC, id DESC'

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
    
    bank_account = fields.Char(string='Bank Account', help='Bank Account Number for Finance Tickets')
    registration_number = fields.Char(string='Registration Number', help='Registration Number for Finance Tickets')
    username = fields.Char(string='Username', help='Username for Finance Tickets')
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
        store=True,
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
    rating = fields.Selection([
        ('0', 'Not Rated'),
        ('1', '1 Star'),
        ('2', '2 Stars'),
        ('3', '3 Stars'),
        ('4', '4 Stars'),
        ('5', '5 Stars'),
    ], string='Rating', default='0', tracking=True)
    rating_comment = fields.Text(string="Rating Comment", tracking=True)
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
    
    # Logistic Support Fields
    quantity = fields.Integer(string='Quantity', required=True)
    logistic_phone = fields.Char(string='Phone Number')
    logistics_category = fields.Selection([
        ('consent_form_type', 'Consent Form Type'),
        ('role_paper', 'Role Paper'),
        ('fota', 'FOTA'),
        ('sanitizer', 'Sanitizer'),
        ('divider', 'Divider'),
        ('failed_device', 'Failed Device'),
        ('kit_transportation', 'Kit Transportation')
    ], string='Logistics Category')
    consent_form_type_id = fields.Many2many('consent.form.type', string='Consent Form Type')
    device_name = fields.Char(string='Device Name')
    officer_name = fields.Char(string='Officer Name')
    location_to = fields.Many2one('ticket.location', string='Location (To)')
    transportation_date = fields.Date(string='Transportation Date')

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
    date_to = fields.Date(string='To Date', default=fields.Date.today)
    issue_fixed = fields.Selection([
        ('yes', 'Yes'),
        ('no', 'No'),
    ], string='Issue Fixed?', default='no', tracking=True,
        help='Indicate if the ticket issue has the issue fixed.')
    
    is_issue_fixed_bool = fields.Boolean(
        string='Issue Fixed?',
        compute='_compute_is_issue_fixed_bool',
        inverse='_inverse_is_issue_fixed_bool',
        store=False
    )
    
    resolution = fields.Html(
        string='Resolution',
        help='Detailed resolution of the issue.'
    )

    @api.depends('issue_fixed')
    def _compute_is_issue_fixed_bool(self):
        for rec in self:
            rec.is_issue_fixed_bool = (rec.issue_fixed == 'yes')

    def _inverse_is_issue_fixed_bool(self):
        for rec in self:
            if rec.is_issue_fixed_bool:
                rec.issue_fixed = 'yes'
                done_stage = self.env['ticket.stage'].search([('name', '=', 'Done')], limit=1)
                if not done_stage:
                    done_stage = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)
                if done_stage:
                    rec.stage_id = done_stage.id
            else:
                rec.issue_fixed = 'no'

    issue_fixed_visible = fields.Boolean(
        compute='_compute_issue_fixed_visible',
        store=False
    )
    portal_url = fields.Char(string='Portal URL', compute='_compute_portal_url')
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
    escalated_by = fields.Many2one(
        'res.users',
        string="Escalated By",
        help="User who performed the escalation."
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
    resolved_date = fields.Datetime(
        string='Resolved On',
        compute='_compute_resolved_date',
        store=True
    )
    escalation_reason = fields.Text(
        string='Escalation Reason',
        readonly=True,
        help='Reason provided by the assignee when the ticket was escalated.'
    )
    forwarded_to_manager = fields.Boolean(
        string="Forwarded to Manager",
        default=False,
        help="True if ticket was forwarded to manager group from Draft stage."
    )
    submitted_to_finance = fields.Boolean(
        string="Submitted to Finance",
        default=False,
        help="True if ticket was submitted to Finance Officer from In Progress stage."
    )
    is_tech_category = fields.Boolean(
        string="Is Technical Category",
        compute='_compute_category_flags',
        store=False
    )
    is_admin_category = fields.Boolean(
        string="Is Admin Category",
        compute='_compute_category_flags',
        store=False
    )
    is_finance_category = fields.Boolean(
        string="Is Finance Category",
        compute='_compute_category_flags',
        store=False
    )
    is_in_progress = fields.Boolean(
        string="Is In Progress Stage",
        compute='_compute_stage_flags',
        store=False
    )
    can_assign = fields.Boolean(
        string="Can Assign",
        compute='_compute_action_visibility',
        store=False
    )
    can_forward = fields.Boolean(
        string="Can Forward",
        compute='_compute_action_visibility',
        store=False
    )
    can_submit_to_finance = fields.Boolean(
        string="Can Submit to Finance",
        compute='_compute_action_visibility',
        store=False
    )
    escalated_to_ceo = fields.Boolean(
        string="Escalated to CEO",
        default=False,
        help="True if ADMIN ticket was escalated to CEO group."
    )
    formally_assigned = fields.Boolean(
        string='Formally Assigned',
        default=False,
        help='True when ticket is assigned via Assign button (not auto-assignment)'
    )
    
    can_escalate_to_ceo = fields.Boolean(
        string="Can Escalate to CEO",
        compute='_compute_can_escalate_to_ceo',
        store=False,
    )
    can_escalate = fields.Boolean(
        string="Can Escalate",
        compute='_compute_action_visibility',
        store=False
    )
    is_manager = fields.Boolean(
        compute='_compute_is_manager',
        store=False,
        help="True if the current user belongs to the Helpdesk Manager group."
    )
    is_finance_officer = fields.Boolean(
        compute='_compute_is_finance_officer',
        store=False,
        help="True if the current user belongs to the Helpdesk Finance Officer group."
    )
    #This is added to compute the ticket details page url,software displays only software tickets details,cloud displays only cloud tickets details,hardware displays only hardware tickets details,nid displays only nid tickets details
    def _compute_portal_url(self):
        for ticket in self:
            if ticket._name == 'ticket.helpdesk.software':
                ticket.portal_url = '/my/tickets/software/%s' % ticket.id
            elif ticket._name == 'ticket.helpdesk.hardware':
                ticket.portal_url = '/my/tickets/hardware/%s' % ticket.id
            elif ticket._name == 'ticket.helpdesk.cloud':
                ticket.portal_url = '/my/tickets/cloud/%s' % ticket.id
            else:
                ticket.portal_url = '/my/tickets/nid/%s' % ticket.id
    @api.depends_context('uid')
    def _compute_is_manager(self):
        manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_manager')
        for rec in self:
            rec.is_manager = manager_group and self.env.user in manager_group.users

    @api.depends_context('uid')
    def _compute_is_finance_officer(self):
        finance_group = self.env.ref('odoo_website_helpdesk.helpdesk_finance_officer')
        for rec in self:
            rec.is_finance_officer = finance_group and self.env.user in finance_group.users

    @api.constrains('registration_number', 'category_id')
    def _check_registration_number(self):
        for ticket in self:
            if ticket.category_id.code == 'FINANCE' and ticket.registration_number:
                if not ticket.registration_number.isdigit():
                    raise ValidationError(_("Registration Number must contain only digits."))
                if len(ticket.registration_number) != 29:
                    raise ValidationError(_("Registration Number must be exactly 29 digits long."))

    @api.constrains('phone')
    def _check_phone(self):
        for ticket in self:
            if ticket.phone:
                if not ticket.phone.isdigit():
                    raise ValidationError(_("Phone Number must contain only digits."))
                if len(ticket.phone) != 10:
                    raise ValidationError(_("Phone Number must be exactly 10 digits long."))
                if not ticket.phone.startswith('0'):
                    raise ValidationError(_("Phone Number must start with '0'."))

    @api.constrains('bank_account')
    def _check_bank_account(self):
        for ticket in self:
            if ticket.bank_account:
                if not ticket.bank_account.isdigit():
                    raise ValidationError(_("Bank Account must contain only digits."))
                if len(ticket.bank_account) != 13:
                    raise ValidationError(_("Bank Account must be exactly 13 digits long."))

    @api.constrains('quantity')
    def _check_quantity(self):
        for ticket in self:
            if ticket.quantity and ticket.quantity <= 0:
                raise ValidationError(_("Quantity must be greater than zero."))

    @api.constrains('username', 'category_id')
    def _check_username(self):
        for ticket in self:
            if ticket.category_id.code == 'FINANCE' and not ticket.username:
                raise ValidationError(_("Username is required for Finance tickets."))

    @api.constrains('transportation_date')
    def _check_transportation_date(self):
        for ticket in self:
            if ticket.transportation_date:
                if ticket.transportation_date < fields.Date.today():
                    raise ValidationError(_("Transportation Date cannot be in the past."))

    @api.depends('category_id.code', 'forwarded_to_manager', 'issue_fixed', 'escalated_to_ceo', 'assigned_user_id', 'is_assignee', 'stage_id.name')
    def _compute_can_escalate_to_ceo(self):
        manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_manager')
        is_manager = self.env.user in manager_group.users if manager_group else False

        for ticket in self:
            is_in_progress = ticket.stage_id.name == 'In Progress'
            is_admin = ticket.category_id.code == 'ADMIN'
            forwarded = ticket.forwarded_to_manager
            not_resolved = ticket.issue_fixed != 'yes'
            not_already_escalated = not ticket.escalated_to_ceo

            regular_assignee_can = (
                ticket.is_assignee and 
                is_admin and 
                forwarded and 
                not_resolved and 
                not_already_escalated
            )
            manager_can = (
                is_manager and
                is_in_progress and
                is_admin and
                forwarded and
                not_resolved and
                not_already_escalated
            )

            ticket.can_escalate_to_ceo = regular_assignee_can or manager_can

    @api.depends('category_id', 'category_id.code')
    def _compute_category_flags(self):
        for rec in self:
            rec.is_tech_category = rec.category_id.code == 'TECH'
            rec.is_admin_category = rec.category_id.code == 'ADMIN'
            rec.is_finance_category = rec.category_id.code == 'FINANCE'

    @api.depends('stage_id', 'stage_id.name')
    def _compute_stage_flags(self):
        for rec in self:
            rec.is_in_progress = rec.stage_id.name == 'In Progress'

    @api.depends('category_id.code', 'assigned_user_id', 'issue_fixed', 'issue_fixed_visible', 'stage_id.name')
    def _compute_action_visibility(self):
        for rec in self:
            tech = rec.category_id.code == 'TECH'
            admin = rec.category_id.code == 'ADMIN'
            finance = rec.category_id.code == 'FINANCE'
            in_progress = rec.stage_id.name == 'In Progress'
            fixed = rec.issue_fixed_visible and rec.issue_fixed == 'yes'
            is_assignee = rec.assigned_user_id.id == self.env.uid
            already_submitted = rec.submitted_to_finance
            
            is_supervisor = self.env.user.has_group('odoo_website_helpdesk.helpdesk_user')
            rec.can_assign = (
                tech and 
                in_progress and 
                not rec.formally_assigned and
                not fixed and 
                is_supervisor
            )

            rec.can_forward = (
                admin and 
                in_progress and 
                not rec.forwarded_to_manager and 
                not fixed and 
                is_supervisor
            )

            rec.can_submit_to_finance = (
                finance and 
                in_progress and 
                not fixed and 
                not already_submitted
            )

            rec.can_escalate = (
                tech and 
                in_progress and 
                rec.formally_assigned and 
                is_assignee and 
                not fixed and 
                not rec.escalated
            )
            
    @api.depends('assigned_user_id', 'stage_id', 'issue_fixed')
    def _compute_is_assignee(self):
        for rec in self:
            rec.is_assignee = (
                rec.assigned_user_id and
                rec.assigned_user_id.id == self.env.uid and
                rec.stage_id and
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
    
    @api.depends('message_ids.tracking_value_ids')
    def _compute_resolved_by(self):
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
                user = self.env['res.users'].search([('partner_id', '=', tracking.mail_message_id.author_id.id)], limit=1)
                ticket.resolved_by = user.id if user else False
            else:
                ticket.resolved_by = False

    def _get_next_available_user(self, group, exclude_users=None):
        """
        Smart Round Robin Logic:
        1. Find the last assigned user for this specific Ticket Model.
        2. Cycle through the group's users starting from the next one.
        3. Check if the candidate is 'Busy' (has 'Inbox' tickets).
        4. If free, assign to them.
        5. If all are busy, fall back to the next user in sequence (Standard Round Robin).
        
        :param group: The res.groups record to pick users from
        :param exclude_users: Optional recordset of res.users to explicitly exclude
        """
        if not group or not group.users:
            return False

        # 1. Get Sorted Candidates
        # Filter out excluded users immediately
        potential_users = group.users
        if exclude_users:
            potential_users = potential_users - exclude_users
            
        if not potential_users:
            return False

        candidates = potential_users.sorted(key=lambda u: u.id)
        candidate_ids = candidates.ids
        
        # 2. Find Last Assigned User
        # self.id is the current ticket (if created), so exclude it
        domain = [
            ('assigned_user_id', '!=', False),
            ('assigned_user_id', 'in', candidate_ids) # Only consider users currently in the group
        ]
        if self.id:
            domain.append(('id', '!=', self.id))
            
        last_ticket = self.search(domain, order='create_date desc, id desc', limit=1)
        
        start_index = 0
        if last_ticket:
            last_user = last_ticket.assigned_user_id
            if last_user.id in candidate_ids:
                current_index = candidate_ids.index(last_user.id)
                start_index = (current_index + 1) % len(candidates)
        
        # 3. Iterate candidates to find a free one
        # We try exactly len(candidates) times
        available_candidate = False
        fallback_candidate = candidates[start_index] # If everyone is busy, this is who it goes to (Next in line)

        for i in range(len(candidates)):
            index = (start_index + i) % len(candidates)
            user = candidates[index]
            
            # Check if busy
            # Busy = Has any ticket of this model in 'Inbox'
            busy_count = self.search_count([
                ('assigned_user_id', '=', user.id),
                ('stage_id.name', '=', 'Inbox'),
                ('issue_fixed', '!=', 'yes') # Ensure resolved tickets don't count if stage didn't update
            ])
            
            if busy_count == 0:
                available_candidate = user
                break
        
        # 4. Return Result
        if available_candidate:
            return available_candidate
        else:
            # Everyone is busy, return the fallback (Round Robin next)
            return fallback_candidate

    @api.model
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].sudo().create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id,
        })

    def send_logistics_notification(self):
        logistics_group = self.env.ref('odoo_website_helpdesk.helpdesk_logistics_personnel', raise_if_not_found=False)
        if not logistics_group:
            return

        for user in logistics_group.users:
            self.send_notification(
                message=_(
                    "New Logistics Support Ticket Created: {ticket_name}\n"
                    "Created by: {created_by}\n"
                    "Category: {category}"
                ).format(
                    ticket_name=self.name,
                    created_by=self.create_uid.name,
                    category=dict(self._fields['logistics_category'].selection).get(self.logistics_category) or self.logistics_category
                ),
                user=user,
                title=_("New Logistics Ticket: {ticket_name}").format(ticket_name=self.name),
                model='ticket.helpdesk',
                res_id=self.id
            )

    @api.depends('message_ids.tracking_value_ids')
    def _compute_resolved_date(self):
        Tracking = self.env['mail.tracking.value']
        for ticket in self:
            tracking = Tracking.search([
                ('mail_message_id.model', '=', 'ticket.helpdesk'),
                ('mail_message_id.res_id', '=', ticket.id),
                ('field_id.name', '=', 'issue_fixed'),
                ('new_value_char', '=', 'Yes')
            ], order='id desc', limit=1)
            ticket.resolved_date = tracking.create_date if tracking else False

    @api.depends('stage_id', 'category_id', 'forwarded_to_manager', 'assigned_user_id', 'team_head_id', 'submitted_to_finance', 'issue_fixed')
    def _compute_issue_fixed_visible(self):
        done_stage_names = {'Done', 'Closed', 'Cancelled'}
        
        manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_manager')
        team_leader_group = self.env.ref('odoo_website_helpdesk.helpdesk_team_leader')
        supervisor_group = self.env.ref('odoo_website_helpdesk.helpdesk_user')
        ceo_group = self.env.ref('odoo_website_helpdesk.helpdesk_ceo')
        finance_group = self.env.ref('odoo_website_helpdesk.helpdesk_finance_officer')

        is_manager = manager_group and (self.env.user in manager_group.users)
        is_team_leader = team_leader_group and (self.env.user in team_leader_group.users)
        is_supervisor = supervisor_group and (self.env.user in supervisor_group.users)
        is_ceo = ceo_group and (self.env.user in ceo_group.users)
        is_finance_officer = finance_group and (self.env.user in finance_group.users)

        for rec in self:
            is_tech = rec.category_id.code == 'TECH'
            is_admin = rec.category_id.code == 'ADMIN'
            is_finance = rec.category_id.code == 'FINANCE'
            in_progress = rec.stage_id.name == 'In Progress'
            is_done = rec.stage_id.name in done_stage_names
            is_forwarded = rec.forwarded_to_manager
            is_submitted = rec.submitted_to_finance
            is_assignee = rec.assigned_user_id.id == self.env.uid
            is_team_leader_assigned = rec.team_head_id.id == self.env.uid

            if rec.issue_fixed == 'yes':
                rec.issue_fixed_visible = (
                    is_assignee or
                    is_team_leader_assigned or
                    is_manager or
                    is_ceo or
                    is_supervisor or
                    is_finance_officer
                )
                continue

            tech_visible = is_tech and (in_progress or is_done)
            admin_visible = is_admin and in_progress and is_manager
            forwarded_visible = is_forwarded and is_manager
            finance_visible = is_finance and in_progress and is_finance_officer
            submitted_visible = is_submitted and is_finance_officer
            leader_visible = is_tech and in_progress and is_assignee and is_team_leader_assigned

            rec.issue_fixed_visible = (
                tech_visible or
                admin_visible or
                forwarded_visible or
                finance_visible or
                submitted_visible or
                leader_visible
            )
           
    @api.onchange('issue_fixed')
    def _onchange_issue_fixed(self):
        if self.category_id.code not in ('TECH', 'FINANCE') or self.issue_fixed != 'yes':
            return

        done_stage = self.env['ticket.stage'].search([('name', '=', 'Done')], limit=1)
        if not done_stage:
            done_stage = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)

        if done_stage:
            self.stage_id = done_stage
          
    def _escalate_to_team_leader(self):
        self.ensure_one()

        leader = False
        if self.team_id and self.team_id.team_lead_id:
            leader = self.team_id.team_lead_id
        else:
            leader = self.env['res.users'].sudo().search([
                ('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_team_leader').id)
            ], limit=1)

        if not leader:
            raise ValidationError(
                _("Cannot escalate: No team leader defined and no user in 'Technical Support' group.")
            )

        self.assigned_user_id = leader
        self.escalated = True
        self.escalated_by = self.env.user

    def _submit_to_finance_officer(self):
        self.ensure_one()

        officer = self.env['res.users'].sudo().search([
            ('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_finance_officer').id)
        ], limit=1)

        if not officer:
            raise ValidationError(
                _("Cannot submit: No user in 'Finance Officer' group.")
            )

        self.assigned_user_id = officer
        self.submitted_to_finance = True
        self.escalated_by = self.env.user

    @api.model
    def ensure_core_categories_exist(self):
        categories = [
            {'name': 'Technical', 'code': 'TECH'},
            {'name': 'Admin',     'code': 'ADMIN'},
            {'name': 'Finance',   'code': 'FINANCE'},
        ]

        for vals in categories:
            category = self.sudo().search([('code', '=', vals['code'])], limit=1)
            if not category:
                self.sudo().create(vals)
            else:
                category.sudo().write({'name': vals['name']})

    @api.onchange('team_id', 'team_head_id')
    def _onchange_team_id(self):
        li = self.team_id.member_ids.mapped('id')
        return {'domain': {'assigned_user_id': [('id', 'in', li)]}}

    @api.depends('team_id')
    def _compute_team_head_id(self):
        for record in self:
            record.team_head_id = record.team_id.team_lead_id.id

    @api.model
    def _activate_languages(self):
        languages_config = [
            ('am_ET', 'አማርኛ'),
            ('om_ET', 'Afaan Oromoo')
        ]
        
        for code, name in languages_config:
            lang = self.env['res.lang'].with_context(active_test=False).search([('code', '=', code)], limit=1)
            
            lang_vals = {
                'name': name,
                'code': code,
                'iso_code': code,
                'url_code': code[:2],
                'direction': 'ltr',
                'date_format': '%d/%m/%Y',
                'time_format': '%H:%M:%S',
                'decimal_point': '.',
                'grouping': '[3,0]',
                'active': True,
            }
            
            if 'google_translate' in self.env['res.lang']._fields:
                lang_vals['google_translate'] = False
            
            if not lang:
                self.env['res.lang'].create(lang_vals)
            else:
                update_vals = {'active': True, 'name': name}
                if 'google_translate' in self.env['res.lang']._fields:
                    update_vals['google_translate'] = False
                lang.write(update_vals)

    @api.model
    def _get_done_stage(self):
        return self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)

    @api.onchange('stage_id')
    def _onchange_stage_id(self):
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
   
    def _default_stage_id(self):
        return self.env['ticket.stage'].search([('name', '=', 'Draft')], limit=1)
   
    def toggle_issue_fixed(self):
        done_stage = self.env['ticket.stage'].search([('name', '=', 'Done')], limit=1)
        if not done_stage:
            done_stage = self.env['ticket.stage'].search([('closing_stage', '=', True)], limit=1)

        for ticket in self:
            old_value = ticket.issue_fixed
            new_value = 'yes' if old_value in (False, 'no') else 'no'
            vals = {'issue_fixed': new_value}

            if new_value == 'yes' and done_stage:
                vals['stage_id'] = done_stage.id

            if (new_value == 'no'
                    and ticket.category_id.code == 'TECH'
                    and self.env.user == ticket.assigned_user_id
                    and old_value != 'no'):
                ticket._escalate_to_team_leader()

            ticket.with_context(
                tracking_disable=False,
                mail_create_nolog=True,
                mail_create_nosubscribe=True,
                skip_resolved_by_compute=True
            ).write(vals)
           
    def escalate_ticket(self):
        self.ensure_one()
        if self.env.user != self.assigned_user_id:
            raise ValidationError(_("Only the assigned user can escalate the ticket."))
        if self.category_id.code != 'TECH':
            raise ValidationError(_("Only TECH tickets can be escalated."))

        return {
            'type': 'ir.actions.act_window',
            'name': _('Escalate Ticket – Reason'),
            'res_model': 'escalate.ticket.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_ticket_id': self.id,
            },
            'views': [(False, 'form')],
        }

    def submit_to_finance(self):
        self.ensure_one()
        if self.env.user != self.assigned_user_id:
            raise ValidationError(_("Only the assigned user can submit the ticket to finance."))
        if self.category_id.code != 'FINANCE':
            raise ValidationError(_("Only FINANCE tickets can be submitted to finance."))

        return {
            'type': 'ir.actions.act_window',
            'name': _('Submit to Finance – Reason'),
            'res_model': 'submit.to.finance.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_ticket_id': self.id,
            },
            'views': [(False, 'form')],
        }

    def assign_to_teamleader(self):
        if self.team_id:
            self.team_head_id = self.team_id.team_lead_id.id
        else:
            raise ValidationError("Please choose a Helpdesk Team")

    def forward_to_manager(self):
        self.ensure_one()
        if self.stage_id.name != 'Submitted':
            raise ValidationError(_("This ticket is not in the 'Submitted' stage."))

        if not self.team_id or not self.team_id.team_lead_id:
            raise ValidationError(_("No team or team leader assigned. Cannot forward."))

        self.reason = "Forwarded from Submitted stage by %s" % self.env.user.name

        title = _("Ticket Forwarded to You")
        message = f"Ticket {self.name} has been forwarded to you.\n"
        self.send_notification(message, self.team_id.team_lead_id, title, 'ticket.helpdesk', self.id)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Ticket forwarded to %s') % self.team_id.team_lead_id.name,
                'type': 'success',
                'sticky': False,
            }
        }

    def _compute_show_category(self):
        show_category = self._default_show_category()
        for rec in self:
            rec.show_category = show_category

    def _compute_show_create_task(self):
        show_create_task = self._default_show_create_task()
        for record in self:
            record.show_create_task = show_create_task

    def auto_close_ticket(self):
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
        return self.env['ticket.stage'].search([('name', '=', 'Draft')], limit=1).id

    def _read_group_stage_ids(self, stages, domain):
        return self.env['ticket.stage'].search([])

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('ticket.helpdesk')
            
            category_id = vals.get('category_id')
            if category_id and isinstance(category_id, int):
                category = self.env['helpdesk.category'].sudo().browse(category_id)
                if category.exists() and category.code in ('TECH', 'ADMIN', 'FINANCE'):
                    if not self.env.user._is_public():
                        vals['assigned_user_id'] = self.env.user.id
        
        tickets = super().create(vals_list)

        for ticket in tickets:
            if ticket.logistics_category:
                ticket.send_logistics_notification()
        
        return tickets

    def write(self, vals):
        if vals.get('issue_fixed') == 'yes':
            vals['assigned_user_id'] = self.env.user.id
        
        if 'stage_id' in vals:
            new_stage = self.env['ticket.stage'].browse(vals['stage_id'])
            if new_stage.name == 'In Progress':
                for rec in self:
                    if self.env.user.has_group('odoo_website_helpdesk.helpdesk_user'):
                        if rec.category_id.code == 'TECH':
                            vals['assigned_user_id'] = self.env.user.id
                            vals['formally_assigned'] = False
                        elif rec.category_id.code in ('ADMIN', 'FINANCE'):
                            vals['assigned_user_id'] = self.env.user.id
                        break

        if 'stage_id' in vals:
            new_stage = self.env['ticket.stage'].browse(vals['stage_id'])
            is_closing = new_stage.closing_stage or new_stage.cancel_stage
            supervisor_group = self.env.ref('odoo_website_helpdesk.helpdesk_user')

            for rec in self:
                current_stage_name = rec.stage_id.name
                if current_stage_name in ('Draft', 'In Progress') and is_closing:
                    if supervisor_group and self.env.user in supervisor_group.users:
                        raise ValidationError(
                            _("Supervisors are not allowed to move tickets from Draft or In Progress to a closing stage.")
                        )

        for rec in self:
            if 'stage_id' in vals:
                old_stage = rec.stage_id
                new_stage = self.env['ticket.stage'].browse(vals['stage_id'])
                if old_stage.name == 'In Progress' and new_stage.name in ('Done', 'Closed'):
                    if rec.category_id.code in ('TECH', 'FINANCE'):
                        if rec.issue_fixed != 'yes' and vals.get('issue_fixed') != 'yes':
                            raise ValidationError(_("Tickets can only be moved to Done after they are resolved."))
                
                if old_stage.name == 'Done' and new_stage.name == 'Closed':
                    is_supervisor = self.env.user.has_group('odoo_website_helpdesk.helpdesk_user')
                    is_higher_level = (
                        self.env.user.has_group('odoo_website_helpdesk.helpdesk_team_leader') or
                        self.env.user.has_group('odoo_website_helpdesk.helpdesk_manager') or
                        self.env.user.has_group('odoo_website_helpdesk.helpdesk_ceo')
                    )
                    if is_supervisor and not is_higher_level:
                        raise ValidationError(_("Supervisors are not allowed to move tickets from Done to Closed."))

            if 'issue_fixed' in vals and vals['issue_fixed'] == 'no':
                if rec.category_id.code == 'TECH' and self.env.user == rec.assigned_user_id:
                    rec._escalate_to_team_leader()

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

        if 'stage_id' in vals:
            for rec in self:
                if rec.escalated:
                    if not (self.env.user.has_group('odoo_website_helpdesk.helpdesk_team_leader') or 
                            self.env.user.has_group('odoo_website_helpdesk.helpdesk_manager') or 
                            self.env.user.has_group('odoo_website_helpdesk.helpdesk_cloud_dept_manager') or
                            self.env.user.has_group('odoo_website_helpdesk.helpdesk_cloud_finance') or
                            self.env.user.has_group('odoo_website_helpdesk.helpdesk_cloud_dept_manager') or
                            self.env.user.has_group('base.group_user') or
                            self.env.user.has_group('odoo_website_helpdesk.helpdesk_ceo')):
                        raise ValidationError(_("This ticket is escalated. You cannot move it to another stage."))

        res = super().write(vals)

        if 'assigned_user_id' in vals:
            self.flush_recordset(['assigned_user_id'])

        return res
   
    def action_create_invoice(self):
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
        return {
            'name': 'Tasks',
            'domain': [('ticket_id', '=', self.id)],
            'res_model': 'project.task',
            'view_id': False,
            'view_mode': 'list,form',
            'type': 'ir.actions.act_window',
        }

    def action_open_invoices(self):
        return {
            'name': 'Invoice',
            'domain': [('ticket_id', '=', self.id)],
            'res_model': 'account.move',
            'view_id': False,
            'view_mode': 'list,form',
            'type': 'ir.actions.act_window',
        }

    def action_open_merged_tickets(self):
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
    def search(self, args, offset=0, limit=None, order=None):
        args = args or []
        view_filter = self.env.context.get('view_mode_filter')

        if view_filter == 'assigned_cities':
            city_ids = self.env.user.assigned_city_ids.ids
            if city_ids:
                args = ['&', ('location_id', 'in', city_ids), ('assigned_user_id', '!=', self.env.uid)] + args
            else:
                args = [('id', '=', False)] + args

        elif view_filter == 'my_tickets':
            base = ['|', ('assigned_user_id', '=', self.env.uid), ('team_head_id', '=', self.env.uid)]

            if self.env.user.has_group('odoo_website_helpdesk.helpdesk_user'):
                city_ids = self.env.user.assigned_city_ids.ids
                if city_ids:
                    finance_in_my_cities = [
                        '&',
                        ('category_id.code', '=', 'FINANCE'),
                        ('location_id', 'in', city_ids)
                    ]
                    base = ['|'] + base + finance_in_my_cities

            args = base + args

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

    def action_open_forward_wizard(self):
        self.ensure_one()
        if self.stage_id.name != 'In Progress':
            raise ValidationError(_("Forwarding to manager is only allowed from the In progress stage."))

        manager_group = self.env.ref('odoo_website_helpdesk.helpdesk_manager')
        if not manager_group or not manager_group.users:
            raise ValidationError(_("No users found in the Helpdesk Manager group. Cannot forward."))

        return {
            'type': 'ir.actions.act_window',
            'name': _('Escalate to Manager'),
            'res_model': 'forward.to.manager.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_ticket_id': self.id,
            },
        }

    def action_open_submit_to_finance_wizard(self):
        self.ensure_one()
        if self.stage_id.name != 'In Progress':
            raise ValidationError(_("Submitting to finance is only allowed from the In progress stage."))

        finance_group = self.env.ref('odoo_website_helpdesk.helpdesk_finance_officer')
        if not finance_group or not finance_group.users:
            raise ValidationError(_("No users found in the Helpdesk Finance Officer group. Cannot submit."))

        return {
            'type': 'ir.actions.act_window',
            'name': _('Escalate to Finance Officer'),
            'res_model': 'submit.to.finance.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_ticket_id': self.id,
            },
        }

    def escalate_ticket(self):
        self.ensure_one()

        leader = self.team_id.team_lead_id if self.team_id and self.team_id.team_lead_id else False
        if not leader:
            leader = self.env['res.users'].sudo().search([
                ('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_team_leader').id)
            ], limit=1)

        if not leader:
            raise ValidationError(
                _("Cannot escalate: No team leader defined and no user in 'Technical Support' group.")
            )

        self.write({
            'escalated': True,
        })

    def action_open_escalate_ceo_wizard(self):
        self.ensure_one()
        if self.category_id.code != 'ADMIN':
            raise ValidationError(_("Only ADMIN category tickets can be escalated to CEO."))
        if not self.forwarded_to_manager:
            raise ValidationError(_("This ticket must be forwarded to manager first."))
        if self.issue_fixed == 'yes':
            raise ValidationError(_("Cannot escalate a resolved ticket."))
        if self.escalated_to_ceo:
            raise ValidationError(_("This ticket has already been escalated to CEO."))

        return {
            'type': 'ir.actions.act_window',
            'name': _('Escalate to CEO'),
            'res_model': 'escalate.to.ceo.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_ticket_id': self.id,
            },
        }

    def action_open_escalate_wizard(self):
        self.ensure_one()
        if self.env.user != self.assigned_user_id:
            raise ValidationError(_("Only the assigned user can escalate the ticket."))
        if self.category_id.code != 'TECH':
            raise ValidationError(_("Only TECH tickets can be escalated."))
        if self.escalated:
            raise ValidationError(_("This ticket has already been escalated."))

        return {
            'type': 'ir.actions.act_window',
            'name': _('Escalate Ticket'),
            'res_model': 'escalate.ticket.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id},
        }

    def _build_chart_config(self, labels, values, chart_type, title):
        base = {
            "labels": labels,
            "datasets": [{
                "label": title,
                "data": values,
            }]
        }

        colors = [
            '#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0',
            '#9966FF', '#FF9F40', '#C9CBCF', '#8AC249',
            '#F6C85F', '#6F98E2'
        ]
        base["datasets"][0]["backgroundColor"] = colors[:len(values)]
        if chart_type != 'pie':
            base["datasets"][0]["borderColor"] = colors[:len(values)]
            base["datasets"][0]["borderWidth"] = 2

        if chart_type == 'pie':
            pass
        elif chart_type == 'bar':
            base["datasets"][0]["backgroundColor"] = colors[:len(values)]
        elif chart_type == 'line':
            base["datasets"][0]["fill"] = False
            base["datasets"][0]["tension"] = 0.1
            base["datasets"][0]["borderColor"] = '#36A2EB'
            base["datasets"][0]["backgroundColor"] = '#36A2EB'

        return base

    @api.model
    def get_dashboard_data(self, date_start=None, filter_category='all'):
        Ticket = self.sudo()
        uid = self.env.uid
        user = self.env.user
        is_supervisor = user.has_group('odoo_website_helpdesk.helpdesk_user')
        is_finance = user.has_group('odoo_website_helpdesk.helpdesk_finance_officer')
        is_logistics = user.has_group('odoo_website_helpdesk.helpdesk_logistics_personnel')
        is_tech = user.has_group('odoo_website_helpdesk.helpdesk_team_leader')
        is_manager = user.has_group('odoo_website_helpdesk.helpdesk_manager')
        is_ceo = user.has_group('odoo_website_helpdesk.helpdesk_ceo')
       
        dashboard_type = 'default'
        if is_finance:
            dashboard_type = 'finance'
        elif is_logistics:
            dashboard_type = 'logistics'
        elif is_manager or is_ceo:
            dashboard_type = 'manager'
        elif is_tech:
            dashboard_type = 'technical'
        elif is_supervisor:
            dashboard_type = 'supervisor'

        date_domain = []
        if date_start:
            try:
                local_date = fields.Date.from_string(date_start)
                user_tz = self.env.user.tz or 'UTC'
                local = pytz.timezone(user_tz)
                start_local = local.localize(datetime.combine(local_date, datetime.min.time()))
                start_utc = start_local.astimezone(pytz.UTC)
                date_domain = [('create_date', '>=', start_utc.strftime('%Y-%m-%d %H:%M:%S'))]
            except Exception:
                pass

        result = {'dashboard_type': dashboard_type, 'uid': uid}

        def get_chart_data(groupby_field, domain, label_map=None):
            data = Ticket.read_group(domain, [groupby_field], [groupby_field])
            labels = []
            counts = []
            for d in data:
                key = d[groupby_field]
                if not key: 
                    continue
                lbl = key[1] if isinstance(key, tuple) else key
                if label_map and key in label_map:
                    lbl = label_map[key]
                labels.append(lbl)
                counts.append(d[groupby_field + '_count'])
           
            colors = [
                '#4e73df', '#1cc88a', '#36b9cc', '#f6c23e', '#e74a3b',
                '#858796', '#5a5c69', '#f8f9fc', '#4e73df', '#1cc88a'
            ]
            bg_colors = (colors * ((len(counts) // len(colors)) + 1))[:len(counts)]
            return {
                'labels': labels,
                'datasets': [{
                    'data': counts,
                    'backgroundColor': bg_colors,
                    'borderColor': bg_colors,
                    'borderWidth': 1
                }]
            }

        if dashboard_type == 'supervisor':
            city_ids = user.assigned_city_ids.ids
            if city_ids:
                # User Request: "Tickets from My Location" must strictly be from the location, 
                # NOT including tickets assigned from other locations.
                loc_domain = date_domain + [('location_id', 'in', city_ids)]
            else:
                loc_domain = date_domain + [('assigned_user_id', '=', uid)]
            result['supervisor_total_tickets'] = Ticket.search_count(loc_domain)
            result['supervisor_fixed_issues'] = Ticket.search_count(loc_domain + [('issue_fixed', '=', 'yes')])
            result['supervisor_assigned_tickets'] = Ticket.search_count(date_domain + [('assigned_user_id', '=', uid)])
            stage_chart = get_chart_data('stage_id', loc_domain)
            result['supervisor_chart'] = stage_chart
            result['supervisor_assigned_city_ids'] = user.assigned_city_ids.ids

        elif dashboard_type == 'finance':
            fin_domain = date_domain + [('category_id.code', '=', 'FINANCE')]
            created_count = Ticket.search_count(fin_domain)
            fixed_count = Ticket.search_count(fin_domain + [('issue_fixed', '=', 'yes')])
            result['finance_total_tickets'] = created_count
            result['finance_fixed_tickets'] = fixed_count
            result['finance_chart'] = {
                'labels': ['Created', 'Fixed'],
                'datasets': [{
                    'label': 'Tickets',
                    'data': [created_count, fixed_count],
                    'backgroundColor': ['#0d6efd', '#198754'],
                    'borderColor': ['#0d6efd', '#198754'],
                    'borderWidth': 1
                }]
            }

        elif dashboard_type == 'logistics':
            log_domain = date_domain + [('logistics_category', '!=', False)]
            created_count = Ticket.search_count(log_domain)
            fixed_count = Ticket.search_count(log_domain + [('issue_fixed', '=', 'yes')])
            result['logistics_total_tickets'] = created_count
            result['logistics_fixed_tickets'] = fixed_count
            result['logistics_chart'] = {
                'labels': ['Created', 'Fixed'],
                'datasets': [{
                    'label': 'Tickets',
                    'data': [created_count, fixed_count],
                    'backgroundColor': ['#ffc107', '#0dcaf0'],
                    'borderColor': ['#ffc107', '#0dcaf0'],
                    'borderWidth': 1
                }]
            }

        elif dashboard_type == 'technical':
            tech_domain = date_domain + [('category_id.code', '=', 'TECH')]
            result['technical_total_tickets'] = Ticket.search_count(tech_domain)
            result['technical_in_progress_tickets'] = Ticket.search_count(tech_domain + [('stage_id.name', '=', 'In Progress')])
            result['technical_resolved_tickets'] = Ticket.search_count(tech_domain + [('issue_fixed', '=', 'yes')])
            
            # All currently escalated TECH tickets (no date filter)
            tech_escalated_domain = [('category_id.code', '=', 'TECH'), ('escalated', '=', True)]
            result['technical_escalated_tickets'] = Ticket.search_count(tech_escalated_domain)
           
            stage_chart = get_chart_data('stage_id', tech_domain)
            result['technical_chart_pie'] = stage_chart
            result['technical_chart_bar'] = stage_chart
            result['technical_chart_line'] = stage_chart

        elif dashboard_type == 'manager':
            manager_domain = date_domain[:]  # copy for normal counts
            
            # Apply category filter to normal metrics (total, in progress, resolved)
            if filter_category == 'tech':
                manager_domain.append(('category_id.code', '=', 'TECH'))
            elif filter_category == 'finance':
                manager_domain.append(('category_id.code', '=', 'FINANCE'))
            elif filter_category == 'logistics':
                manager_domain.append(('logistics_category', '!=', False))
            elif filter_category == 'admin':
                manager_domain.append(('category_id.code', '=', 'ADMIN'))

            result['manager_total_tickets'] = Ticket.search_count(manager_domain)
            result['manager_in_progress_tickets'] = Ticket.search_count(manager_domain + [('stage_id.name', '=', 'In Progress')])
            result['manager_resolved_tickets'] = Ticket.search_count(manager_domain + [('issue_fixed', '=', 'yes')])

            # Escalated count: Strict Role Separation
            # CEO: Only 'escalated_to_ceo'
            # Manager: Only 'forwarded_to_manager' (EXCLUDING 'escalated_to_ceo')
            
            base_escalation_domain = []
            if is_ceo:
                base_escalation_domain = [('escalated_to_ceo', '=', True)]
            else:
                # Manager sees forwarded tickets, but NOT ones that went up to CEO
                # And usually NOT technical escalations (which are 'escalated=True', not forwarded)
                base_escalation_domain = [
                    ('forwarded_to_manager', '=', True),
                    ('escalated_to_ceo', '=', False)
                ]

            final_escalation_domain = list(base_escalation_domain)
            if filter_category == 'tech':
                final_escalation_domain.append(('category_id.code', '=', 'TECH'))
            elif filter_category == 'finance':
                final_escalation_domain.append(('category_id.code', '=', 'FINANCE'))
            elif filter_category == 'logistics':
                final_escalation_domain.append(('logistics_category', '!=', False))
            elif filter_category == 'admin':
                final_escalation_domain.append(('category_id.code', '=', 'ADMIN'))

            result['manager_escalated_tickets'] = Ticket.search_count(final_escalation_domain)
            result['manager_escalation_domain'] = final_escalation_domain # Pass to JS for click action
           
            stage_chart = get_chart_data('stage_id', manager_domain)
            result['manager_chart_pie'] = stage_chart
            result['manager_chart_bar'] = stage_chart
            result['manager_chart_line'] = stage_chart

        else:
            result['total_issues'] = Ticket.search_count(date_domain)
            result['resolved_issues'] = Ticket.search_count(date_domain + [('stage_id.name', 'in', ['Done', 'Closed'])])
            result['in_progress_issues'] = Ticket.search_count(date_domain + [('stage_id.name', '=', 'In Progress')])
            
            officer_groups = Ticket.read_group(
                date_domain + [('issue_fixed', '=', 'yes'), ('resolved_by', '!=', False)],
                ['resolved_by'],
                ['resolved_by']
            )
            officer_data = []
            for g in officer_groups:
                if g['resolved_by']:
                    officer_data.append({
                        'user_id': g['resolved_by'][0],
                        'name': g['resolved_by'][1],
                        'count': g['resolved_by_count']
                    })
            result['officer_resolved_issues'] = officer_data
            
            loc_chart = get_chart_data('location_id', date_domain)
            result['issue_locations_pie'] = loc_chart
            result['issue_locations_bar'] = loc_chart
            result['issue_locations_line'] = loc_chart
            
            off_labels = [o['name'] for o in officer_data]
            off_counts = [o['count'] for o in officer_data]
            colors = ['#4e73df', '#1cc88a', '#36b9cc', '#f6c23e', '#e74a3b', '#858796', '#5a5c69', '#f8f9fc', '#4e73df', '#1cc88a']
            off_bg_colors = (colors * ((len(off_counts) // len(colors)) + 1))[:len(off_counts)]
            off_chart = {
                'labels': off_labels,
                'datasets': [{
                    'data': off_counts,
                    'backgroundColor': off_bg_colors,
                    'borderColor': off_bg_colors,
                    'borderWidth': 1
                }]
            }
            result['issue_resolved_by_officer_pie'] = off_chart
            result['issue_resolved_by_officer_bar'] = off_chart
            result['issue_resolved_by_officer_line'] = off_chart

        return result
    def _get_rating_summary(self, domain):
        """Shared method: use customer_rating for real customer feedback"""
        tickets = self.search(domain)
        rated_tickets = tickets.filtered(lambda t: t.customer_rating and t.customer_rating != '0')
        
        total_rated = len(rated_tickets)
        if total_rated == 0:
            return {
                'average': 0.0,
                'total_rated': 0,
                'distribution': {'1': 0, '2': 0, '3': 0, '4': 0, '5': 0},
            }
        
        ratings = [int(r.customer_rating) for r in rated_tickets]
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
    def action_print_dashboard_report(self, period=None, date_from=None, date_to=None, stage_id=None):
        period = period or '30'
        today = fields.Date.today()

        if str(period) == 'custom':
            if not date_from or not date_to:
                raise UserError(_("Please select both From and To dates for Custom Range."))
            date_from = fields.Date.from_string(date_from)
            date_to = fields.Date.from_string(date_to)
        else:
            days = int(period) if period.isdigit() else 30
            date_to = today
            date_from = today - timedelta(days=days)

        if date_from > date_to:
            raise UserError(_("'From Date' cannot be after 'To Date'."))

        tz_name = self.env.context.get('tz') or self.env.user.tz or 'UTC'
        local = pytz.timezone(tz_name)

        start_local = datetime.combine(date_from, datetime.min.time())
        end_local = datetime.combine(date_to, datetime.max.time())

        start_utc = local.localize(start_local, is_dst=None).astimezone(pytz.UTC).replace(tzinfo=None)
        end_utc = local.localize(end_local, is_dst=None).astimezone(pytz.UTC).replace(tzinfo=None)

        domain = [
            ('create_date', '>=', start_utc),
            ('create_date', '<=', end_utc),
        ]
        if stage_id:
            domain.append(('stage_id', '=', int(stage_id)))

        tickets = self.sudo().search(domain, order='create_date desc')

        tickets.mapped('resolved_by.name')
        tickets.mapped('assigned_user_id.name')
        tickets.mapped('location_id.name')
        tickets.mapped('stage_id.name')

        report_data = {
            'ticket_ids': tickets.ids,
            'date_from': date_from.strftime('%Y-%m-%d'),
            'date_to': date_to.strftime('%Y-%m-%d'),
            'period_label': dict(self._fields['period'].selection).get(period, 'Custom Range'),
            'stage_name': self.env['ticket.stage'].browse(stage_id).name if stage_id else 'All Statuses',
        }

        report = self.env.ref('odoo_website_helpdesk.action_report_ticket_helpdesk')
        if not report:
            report = self.env['ir.actions.report'].search([('report_name', '=', 'odoo_website_helpdesk.report_ticket_helpdesk_template')], limit=1)
            if not report:
                raise UserError(_('Report template not found.'))

        return report.with_context(report_data=report_data).report_action(tickets, data=report_data)

class ResUsers(models.Model):
    _inherit = 'res.users'

    assigned_city_ids = fields.Many2many(
        comodel_name='ticket.location',
        string='Assigned Cities',
        tracking=True,
        help='Cities assigned to this user for helpdesk tickets.'
    )
    username = fields.Char(string='Username', help='username field')

    @api.model
    def action_assign_cities(self):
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
        if self._context.get('active_id'):
            ticket = self.env['ticket.helpdesk'].browse(self._context['active_id'])
            if ticket.team_id:
                member_ids = ticket.team_id.member_ids.ids
                if member_ids:
                    return [('id', 'in', member_ids)]
        return [('active', '=', True)]

    def action_assign_ticket(self):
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
            'formally_assigned': True,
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
            )
            ticket.send_notification(message, new_user, title, model='ticket.helpdesk', res_id=ticket.id)

        return {'type': 'ir.actions.act_window_close'}

class EscalateTicketWizard(models.TransientModel):
    _name = 'escalate.ticket.wizard'
    _description = 'Escalate Ticket – Reason + Attachments'

    ticket_id = fields.Many2one(
        'ticket.helpdesk',
        string='Ticket',
        required=True,
        ondelete='cascade',
    )
    reason = fields.Text(
        string='Escalation Reason',
        required=True,
    )
    attachment_ids = fields.Many2many(
        'ir.attachment',
        string='Attachments',
        help='Attach logs, screenshots, etc.',
    )

    def action_escalate(self):
        self.ensure_one()
        ticket = self.ticket_id

        leader = ticket.team_id.team_lead_id or self.env['res.users'].sudo().search([
            ('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_team_leader').id)
        ], limit=1)

        if not leader:
            raise ValidationError(_("No team leader found in 'Technical Support' group."))

        ticket.write({
            'assigned_user_id': leader.id,
            'escalated': True,
            'escalated_by': self.env.user.id,
            'escalation_reason': self.reason,
        })

        if self.attachment_ids:
            for att in self.attachment_ids:
                self.env['ir.attachment'].create({
                    'name': att.name,
                    'datas': att.datas,
                    'res_model': 'ticket.helpdesk',
                    'res_id': ticket.id,
                    'public': False,
                    'type': 'binary',
                })
            self.attachment_ids.unlink()

        leader_group = self.env.ref('odoo_website_helpdesk.helpdesk_team_leader')
        for user in leader_group.users:
            ticket.send_notification(
                message=_(
                    "Ticket {ticket_name} has been escalated.\n"
                    "Escalated by: {escalated_by}\n"
                    "Reason: {reason}"
                ).format(
                    ticket_name=ticket.name,
                    escalated_by=self.env.user.name,
                    reason=self.reason or "No reason provided"
                ),
                user=user,
                title=_("Ticket Escalated: {ticket_name}").format(ticket_name=ticket.name),
                model='ticket.helpdesk',
                res_id=ticket.id,
            )

        return {
            'type': 'ir.actions.act_window_close',
            'infos': {
                'type': 'success',
                'title': _('Success'),
                'message': _('Ticket %s escalated to %s') % (ticket.name, leader.name),
                'sticky': True,
            },
        }

class ForwardTicketWizard(models.TransientModel):
    _name = 'forward.ticket.wizard'
    _description = 'Forward Ticket Wizard'

    ticket_id = fields.Many2one(
        'ticket.helpdesk', required=True, readonly=True,
        default=lambda self: self._context.get('active_id')
    )
    assigned_user_id = fields.Many2one(
        'res.users', string="Forward To", required=True,
        domain=lambda self: self._domain_assigned_user()
    )
    reason = fields.Text(string="Reason")

    def _domain_assigned_user(self):
        ticket = self.env['ticket.helpdesk'].browse(self._context.get('active_id'))
        if ticket.team_id:
            return [('id', 'in', ticket.team_id.member_ids.ids)]
        return [('active', '=', True)]

    def action_forward(self):
        self.ensure_one()
        ticket = self.ticket_id

        if ticket.issue_fixed == 'yes':
            raise ValidationError(_("Cannot forward a ticket that is already resolved."))

        vals = {
            'assigned_user_id': self.assigned_user_id.id,
            'reason': self.reason or False,
        }
        ticket.with_context(mail_track_log_only=True).write(vals)

        if self.reason:
            ticket.message_post(
                body=_("Ticket forwarded to %s by %s. Reason: %s") %
                     (self.assigned_user_id.name, self.env.user.name, self.reason),
                message_type='notification'
            )

        title = _("Ticket Forwarded")
        message = (
            f"Ticket '{ticket.name}' has been forwarded to you.\n"
            f"Forwarded by: {self.env.user.name}\n"
        )
        ticket.send_notification(message, self.assigned_user_id, title,
                                 model='ticket.helpdesk', res_id=ticket.id)

        return {'type': 'ir.actions.act_window_close'}

class ForwardToManagerWizard(models.TransientModel):
    _name = 'forward.to.manager.wizard'
    _description = 'Escalate to Manager Group (Silent)'

    ticket_id = fields.Many2one('ticket.helpdesk', required=True, readonly=True, ondelete='cascade')
    manager_id = fields.Many2one('res.users', string='Manager', compute='_compute_manager_id', readonly=True)
    reason = fields.Text(string='Reason', required=True)

    @api.depends('ticket_id')
    def _compute_manager_id(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_manager')
        rep = group.users[:1]
        for wiz in self:
            wiz.manager_id = rep

    def action_forward_to_manager(self):
        self.ensure_one()
        ticket = self.ticket_id

        if ticket.stage_id.name != 'In Progress':
            raise ValidationError(_("Cannot forward: ticket is no longer in In Progress."))

        group = self.env.ref('odoo_website_helpdesk.helpdesk_manager')
        if not group.users:
            raise ValidationError(_("No users in Helpdesk Manager group."))

        rep_manager = group.users[0]

        ticket.with_context(mail_create_nolog=True).write({
            'assigned_user_id': rep_manager.id,
            'reason': self.reason,
            'forwarded_to_manager': True,
            'escalated_by': self.env.user.id,
        })

        for manager in group.users:
            ticket.send_notification(
                message=(f"Ticket {ticket.name} escalated to Manager .\n"),
                user=manager,
                title=_("Escalated to Manager Group"),
                model='ticket.helpdesk',
                res_id=ticket.id,
            )

        return {
            'type': 'ir.actions.act_window_close',
            'infos': {
                'type': 'success',
                'message': _('Escalated to Manager Group (%d notified)') % len(group.users),
            }
        }

class SubmitToFinanceWizard(models.TransientModel):
    _name = 'submit.to.finance.wizard'
    _description = 'Submit to Finance Officer Group (with Attachments)'

    ticket_id = fields.Many2one(
        'ticket.helpdesk', required=True, readonly=True, ondelete='cascade'
    )
    finance_id = fields.Many2one(
        'res.users', string='Finance Officer', compute='_compute_finance_id', readonly=True
    )
    reason = fields.Text(string='Reason', required=True)
    attachment_ids = fields.Many2many(
        'ir.attachment',
        string='Attachments',
        help='Attach supporting documents, receipts, logs, etc.'
    )

    @api.depends('ticket_id')
    def _compute_finance_id(self):
        group = self.env.ref('odoo_website_helpdesk.helpdesk_finance_officer')
        rep = group.users[:1] if group else False
        for wiz in self:
            wiz.finance_id = rep

    def action_submit_to_finance(self):
        self.ensure_one()
        ticket = self.ticket_id

        if ticket.stage_id.name != 'In Progress':
            raise ValidationError(_("Cannot submit: ticket is no longer in In Progress."))

        group = self.env.ref('odoo_website_helpdesk.helpdesk_finance_officer')
        if not group or not group.users:
            raise ValidationError(_("No users in Finance Officer group."))

        rep_finance = group.users[0]

        ticket.with_context(mail_create_nolog=True).write({
            'assigned_user_id': rep_finance.id,
            'reason': self.reason,
            'submitted_to_finance': True,
            'escalated_by': self.env.user.id,
        })

        if self.attachment_ids:
            for att in self.attachment_ids:
                self.env['ir.attachment'].create({
                    'name': att.name,
                    'datas': att.datas,
                    'res_model': 'ticket.helpdesk',
                    'res_id': ticket.id,
                    'public': False,
                    'type': 'binary',
                })
            self.attachment_ids.unlink()

        title = _("Escalated to Finance: %s") % ticket.name
        message = _(
            "Ticket {ticket_name} has been Escalated to Finance.\n"
            "Assigned to: {assigned_name}\n"
            "Reason: {reason}\n"
            "{attachments}"
        ).format(
            ticket_name=ticket.name,
            assigned_name=rep_finance.name,
            reason=self.reason or "No reason provided",
            attachments=_("\nAttachments: ") + ", ".join(
                att.name for att in self.attachment_ids
            ) if self.attachment_ids else ""
        )

        for finance in group.users:
            ticket.send_notification(
                message=message,
                user=finance,
                title=title,
                model='ticket.helpdesk',
                res_id=ticket.id,
            )

        return {
            'type': 'ir.actions.act_window_close',
            'infos': {
                'type': 'success',
                'message': _('Submitted to Finance Officer (%d notified)') % len(group.users),
            }
        }

class EscalateToCeoWizard(models.TransientModel):
    _name = 'escalate.to.ceo.wizard'
    _description = 'Escalate to CEO Wizard'

    ticket_id = fields.Many2one('ticket.helpdesk', required=True, readonly=True, ondelete='cascade')
    reason = fields.Text(string='Escalation Reason', required=True)

    def action_escalate_to_ceo(self):
        self.ensure_one()
        ticket = self.ticket_id

        ceo_group = self.env.ref('odoo_website_helpdesk.helpdesk_ceo')
        if not ceo_group or not ceo_group.users:
            raise ValidationError(_("No users found in Helpdesk CEO group."))

        rep_ceo = ceo_group.users[0]

        ticket.with_context(mail_create_nolog=True).write({
            'assigned_user_id': rep_ceo.id,
            'escalated': True,
            'escalated_to_ceo': True,
            'escalated_by': self.env.user.id,
            'escalation_reason': self.reason,
            'reason': f"Escalated to CEO by {self.env.user.name}: {self.reason}",
            'forwarded_to_manager': True,
        })

        title = f"URGENT: Ticket Escalated to CEO - {ticket.name}"
        message = _(
            "Ticket {ticket_name} has been escalated to CEO.\n"
        ).format(
            ticket_name=ticket.name,
            customer=ticket.customer_id.name or _('Unknown'),
            escalated_by=self.env.user.name,
            reason=self.reason
        )

        for ceo in ceo_group.users:
            ticket.send_notification(
                message=message,
                user=ceo,
                title=title,
                model='ticket.helpdesk',
                res_id=ticket.id
            )

        return {
            'type': 'ir.actions.act_window_close',
            'infos': {
                'type': 'success',
                'title': _('Success'),
                'message': _('Ticket %s has been escalated to CEO (%s)') % (ticket.name, rep_ceo.name),
                'sticky': True,
            }
        }