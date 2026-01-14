from odoo import api, fields, models, _
from odoo.exceptions import UserError

class HardwareAssignTicketWizard(models.TransientModel):
    _name = 'hardware.assign.ticket.wizard'
    _description = 'Assign Hardware Ticket Wizard'

    ticket_id = fields.Many2one('ticket.helpdesk.hardware', string='Ticket', required=True)
    issue_type = fields.Selection(related='ticket_id.issue_type', readonly=True)
    
    # Checkboxes for assignment target
    assign_to_maintenance = fields.Boolean(string="Assign to Maintenance Team")
    assign_to_finance = fields.Boolean(string="Assign to Finance Team")
    
    # Users to assign to - Filtered by domain based on selection
    maintenance_user_id = fields.Many2one(
        'res.users', 
        string='Maintenance User',
        domain=lambda self: [('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_hardware_maintenance').id)]
    )
    
    finance_user_id = fields.Many2one(
        'res.users', 
        string='Finance User',
        domain=lambda self: [('groups_id', 'in', self.env.ref('odoo_website_helpdesk.helpdesk_hardware_finance').id)]
    )
    
    @api.onchange('assign_to_maintenance')
    def _onchange_maintenance(self):
        if self.assign_to_maintenance:
            self.assign_to_finance = False

    @api.onchange('assign_to_finance')
    def _onchange_finance(self):
        if self.assign_to_finance:
            self.assign_to_maintenance = False

    def action_assign(self):
        self.ensure_one()
        user_to_assign = False
        
        if self.assign_to_maintenance:
            if not self.maintenance_user_id:
                raise UserError(_("Please select a Maintenance User."))
            user_to_assign = self.maintenance_user_id
            
        elif self.assign_to_finance:
             if not self.finance_user_id:
                raise UserError(_("Please select a Finance User."))
             user_to_assign = self.finance_user_id
        
        if user_to_assign:
            self.ticket_id.write({
                'assigned_user_id': user_to_assign.id,
                # 'stage_id': self.env.ref('odoo_website_helpdesk.stage_in_progress').id # Already In Progress?
            })
            # Notify user?
            return True
        return {'type': 'ir.actions.act_window_close'}


class HardwareEscalateWizard(models.TransientModel):
    _name = 'hardware.escalate.wizard'
    _description = 'Escalate Hardware Ticket Wizard'

    ticket_id = fields.Many2one('ticket.helpdesk.hardware', string='Ticket', required=True)
    reason = fields.Text(string="Reason for Escalation", required=True)
    
    def action_escalate_to_manager(self):
        self.ensure_one()
        # Find Manager Group Users? 
        # Requirement: "Management issues should be escalated to D/CEO"
        
        self.ticket_id.write({
            'escalated': True,
            'escalated_by': self.env.uid,
            # We might want to clear assigned_user_id or set it to a manager if specific assignment is needed
            # For now, just setting the flag and tracking
        })
        self.ticket_id.message_post(body=_("Ticket has been escalated to Manager (D-CEO). Reason: %s" % self.reason))
        return {'type': 'ir.actions.act_window_close'}

class HardwareEscalateToCEOWizard(models.TransientModel):
     _name = 'hardware.escalate.ceo.wizard'
     _description = 'Escalate Hardware Ticket to CEO Wizard'
     
     ticket_id = fields.Many2one('ticket.helpdesk.hardware', string='Ticket', required=True)
     reason = fields.Text(string="Reason", required=True)

     def action_escalate_to_ceo(self):
         self.ensure_one()
         self.ticket_id.write({
             'escalated_to_ceo': True,
             'escalated_by': self.env.uid,
         })
         self.ticket_id.message_post(body=_("Ticket has been escalated to CEO. Reason: %s" % self.reason))
         return {'type': 'ir.actions.act_window_close'}
