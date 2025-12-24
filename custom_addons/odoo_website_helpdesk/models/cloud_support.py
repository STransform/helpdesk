# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class TicketHelpdeskCloud(models.Model):
    """
    Cloud Services Support Ticket Model
    Inherits from ticket.helpdesk logic but stores in a separate table.
    """
    _name = 'ticket.helpdesk.cloud'
    _description = 'Cloud Services Support Ticket'
    _inherit = ['ticket.helpdesk']

    # --- Cloud Specific Fields ---
    issue_classification = fields.Selection([
        ('technical', 'Technical Issue'),
        ('financial', 'Financial Issue'),
        ('management', 'Management Issue')
    ], string='Issue Classification', help='Classify the issue to determine the workflow path.', tracking=True)

    cloud_service_type = fields.Selection([
        ('hosting', 'Hosting'),
        ('storage', 'Storage'),
        ('security', 'Security'),
        ('other', 'Other')
    ], string='Cloud Service Type', default='other', help='Type of cloud service related to the issue.')

    # Use a separate sequence for Cloud Tickets if needed, or share the main one.
    # For now, let's stick to the parent's default or override if requested.
    # The parent has: default=lambda self: self.env['ir.sequence'].next_by_code('ticket.helpdesk')
    # We might want a distinct sequence 'ticket.helpdesk.cloud' later.

    @api.model
    def create(self, vals):
        # Ensure name is generated if not provided
        if vals.get('name', _('New')) == _('New'):
            # Use the SAME sequence as NID or a new one?
            # Requirement says "Existing NID ... must remain unchanged".
            # It implies Cloud is a separate thing. Let's use a new sequence code if possible,
            # but if it doesn't exist, fallback or use the default.
            # To be safe and consistent with "Inherits from ticket.helpdesk", we let the parent handle it
            # OR we override to use a specific prefix.
            # Parent `name` field has a default. BUT `_inherit` check:
            # If we inherit 'ticket.helpdesk' in `_inherit` list (prototype inheritance), we get a copy of fields.
            # The default on `name` in parent calls `ticket.helpdesk` sequence.
            # That might be confusing if Cloud tickets get NID-xxxxx IDs.
            # Let's override the default for name to use a cloud sequence.
            if 'name' not in vals:
                vals['name'] = self.env['ir.sequence'].next_by_code('ticket.helpdesk.cloud') or _('New')
        
        return super(TicketHelpdeskCloud, self).create(vals)

    def action_classify_issue(self):
        """
        Workflow step: Cloud Engineer classifies the issue.
        """
        self.ensure_one()
        if not self.issue_classification:
            raise ValidationError(_("Please select an Issue Classification before proceeding."))
        
        # Logic based on classification
        if self.issue_classification == 'technical':
            # Stay with Cloud Engineer / Tech Team
            pass # Ready for resolution
        elif self.issue_classification == 'financial':
            # Escalate to Finance
            self._submit_to_finance_officer()
        elif self.issue_classification == 'management':
            # Escalate to Management
            # We might need a specific method for this if parent doesn't have it generally enough
            # Parent has `_escalate_to_team_leader` or generic escalation.
            # Let's assume we maintain the state but flag it.
            pass

    # We might need to override some methods if they hardcode 'ticket.helpdesk'
    # Parent `_compute_resolved_by` searches `mail.tracking.value` for `mail_message_id.model` = 'ticket.helpdesk'
    # Since we are `ticket.helpdesk.cloud`, we need to make sure tracking works.
    
    @api.depends('message_ids.tracking_value_ids')
    def _compute_resolved_by(self):
        # Override to search for THIS model
        if self.env.context.get('skip_resolved_by_compute'):
            return

        Tracking = self.env['mail.tracking.value']
        for ticket in self:
            tracking = Tracking.search([
                ('mail_message_id.model', '=', self._name),  # Dynamic model name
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
        # Override to search for THIS model
        Tracking = self.env['mail.tracking.value']
        for ticket in self:
            tracking = Tracking.search([
                ('mail_message_id.model', '=', self._name), # Dynamic model name
                ('mail_message_id.res_id', '=', ticket.id),
                ('field_id.name', '=', 'issue_fixed'),
                ('new_value_char', '=', 'Yes')
            ], order='id desc', limit=1)
            ticket.resolved_date = tracking.create_date if tracking else False
