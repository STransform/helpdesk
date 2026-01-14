from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class TicketHelpdeskHardware(models.Model):
    """
    Hardware Support Ticket Model
    """
    _name = 'ticket.helpdesk.hardware'
    _description = 'Hardware Support Ticket'
    _inherit = ['ticket.helpdesk', 'mail.thread', 'mail.activity.mixin', 'portal.mixin']

    # --- Hardware Specific Fields ---
    issue_type = fields.Selection([
        ('technical', 'Technical Issue'),
        ('financial', 'Financial Issue'),
        ('management', 'Management Issue')
    ], string='Issue Type', required=True, tracking=True)

    # Sales / Product Integration
    # We use customer_id from parent model
    # product_ids can be used from parent or we can create a specific one if needed.
    # Parent model has product_ids but we might want to be specific about Sold Products.
    # Let's reuse product_ids but add a domain in the view or compute.
    
    # However, the requirement says "list hardware products that have already been sold... total product price should be updated".
    # This implies we might need a relation to sale.order.line or similar, or just product.product with price computation.
    
    hardware_product_ids = fields.Many2many(
        'product.product',
        string='Selected Products',
        domain="[('type', '=', 'product')]", # Assuming hardware is storedable/consumable
        help="Products related to this support ticket."
    )
    
    total_cost = fields.Float(string='Total Product Price', compute='_compute_total_cost', store=True)

    # Workflow Fields
    assigned_user_id = fields.Many2one('res.users', string='Assigned To', tracking=True)
    
    # Visibility Flags
    can_assign_maintenance = fields.Boolean(compute='_compute_action_visibility')
    can_assign_finance = fields.Boolean(compute='_compute_action_visibility')
    can_escalate = fields.Boolean(compute='_compute_action_visibility')
    
    # Groups checks
    is_sales_member = fields.Boolean(compute='_compute_user_groups')
    is_maintenance_member = fields.Boolean(compute='_compute_user_groups')
    is_finance_member = fields.Boolean(compute='_compute_user_groups')
    is_manager = fields.Boolean(compute='_compute_user_groups')
    is_ceo = fields.Boolean(compute='_compute_user_groups')

    issue_fixed_visible = fields.Boolean(compute='_compute_issue_fixed_visible')

    # Escalation
    escalated = fields.Boolean(string="Escalated to Manager", default=False, tracking=True)
    escalated_to_ceo = fields.Boolean(string="Escalated to CEO", default=False, tracking=True)
    escalated_by = fields.Many2one('res.users', string="Escalated By")

    @api.depends('hardware_product_ids')
    def _compute_total_cost(self):
        for ticket in self:
            ticket.total_cost = sum(product.lst_price for product in ticket.hardware_product_ids)

    @api.depends_context('uid')
    def _compute_user_groups(self):
        for ticket in self:
            user = self.env.user
            ticket.is_sales_member = user.has_group('odoo_website_helpdesk.helpdesk_hardware_sales')
            ticket.is_maintenance_member = user.has_group('odoo_website_helpdesk.helpdesk_hardware_maintenance')
            ticket.is_finance_member = user.has_group('odoo_website_helpdesk.helpdesk_hardware_finance')
            ticket.is_manager = user.has_group('odoo_website_helpdesk.helpdesk_hardware_manager')
            ticket.is_ceo = user.has_group('odoo_website_helpdesk.helpdesk_ceo')

    @api.depends('stage_id.name', 'issue_type', 'is_sales_member', 'is_maintenance_member', 'is_finance_member', 'assigned_user_id')
    def _compute_action_visibility(self):
        for ticket in self:
            # Default False
            ticket.can_assign_maintenance = False
            ticket.can_assign_finance = False
            ticket.can_escalate = False
            
            # Logic:
            # Sales Dept moves Draft -> In Progress.
            # In "In Progress":
            # If Technical -> Sales can assign to Maintenance
            # If Financial -> Sales can assign to Finance
            # If Management -> Sales can Escalate (Assign is hidden?)
            
            # Wait, requirement: "Only Technical or Financial issues should enable the Assign button in the In Progress stage."
            # Requirement: "The assignment wizard should include two checkboxes..." implying one button opens a wizard?
            # Or maybe separate buttons? "Forward/Assign button should be activated".
            
            is_in_progress = ticket.stage_id.name == 'In Progress'
            
            if is_in_progress:
                if ticket.is_sales_member:
                    # Logic for Sales Team
                    if ticket.issue_type == 'technical' and not ticket.assigned_user_id:
                         ticket.can_assign_maintenance = True # Or generic 'can_assign'
                    
                    if ticket.issue_type == 'financial' and not ticket.assigned_user_id:
                         ticket.can_assign_finance = True
                    
                    if ticket.issue_type == 'management' and not ticket.escalated:
                         ticket.can_escalate = True
            
            # Additional escalation logic for managers if needed
    
    @api.depends('stage_id.name', 'assigned_user_id', 'escalated', 'escalated_to_ceo')
    def _compute_issue_fixed_visible(self):
        # Sales Department → In Progress stage (Maybe if they resolve it themselves?)
        # Maintenance Team → After assignment
        # Finance Team → After assignment
        # D/CEO → After escalation
        # CEO → After escalation.
        
        for ticket in self:
            visible = False
            user = self.env.user
            
            if ticket.stage_id.name == 'In Progress':
                # Sales
                if ticket.is_sales_member and not ticket.assigned_user_id and not ticket.escalated:
                     visible = True
                
                # Maintenance (if assigned to them/me)
                if ticket.is_maintenance_member and ticket.assigned_user_id == user:
                     visible = True
                     
                # Finance
                if ticket.is_finance_member and ticket.assigned_user_id == user:
                     visible = True
                
                # Manager/CEO
                if ticket.escalated and ticket.is_manager:
                     visible = True
                
                if ticket.escalated_to_ceo and ticket.is_ceo:
                     visible = True
            
            ticket.issue_fixed_visible = visible

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('ticket.helpdesk.hardware') or _('New')
            
        # Default stage (Draft)
        if 'stage_id' not in vals:
             draft_stage = self.env.ref('odoo_website_helpdesk.stage_draft', raise_if_not_found=False)
             if draft_stage:
                 vals['stage_id'] = draft_stage.id
                 
        ticket = super(TicketHelpdeskHardware, self).create(vals)
        
        # Subscribe customer
        if ticket.customer_id:
             ticket.message_subscribe(partner_ids=[ticket.customer_id.id])
             
        return ticket

    def action_assign_wizard(self):
        self.ensure_one()
        return {
            'name': _('Assign Hardware Ticket'),
            'type': 'ir.actions.act_window',
            'res_model': 'hardware.assign.ticket.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id, 'default_issue_type': self.issue_type}
        }

    def action_escalate_wizard(self):
        self.ensure_one()
        return {
            'name': _('Escalate Ticket'),
            'type': 'ir.actions.act_window',
            'res_model': 'hardware.escalate.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_ticket_id': self.id}
        }
        
    def action_mark_resolved(self):
        self.ensure_one()
        done_stage = self.env['ticket.stage'].search([('name', '=', 'Done')], limit=1)
        if done_stage:
            self.write({'stage_id': done_stage.id, 'issue_fixed': 'yes'})
            
