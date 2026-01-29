from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class HardwareAssignTicketWizard(models.TransientModel):
    _name = 'hardware.assign.ticket.wizard'
    _description = 'Assign Hardware Ticket'

    ticket_id = fields.Many2one('ticket.helpdesk.hardware', required=True, ondelete='cascade')

    issue_type = fields.Selection(
        related='ticket_id.issue_type',
        string="Issue Type",
        readonly=True,
        store=False
    )

    assign_target = fields.Selection([
        ('maintenance', 'Maintenance Team'),
        ('finance', 'Finance Team')
    ], string="Assign To", required=True, default='maintenance')

    maintenance_user_id = fields.Many2one(
        'res.users',
        string="Maintenance User"
    )
    finance_user_id = fields.Many2one(
        'res.users',
        string="Finance User"
    )

    reason = fields.Text(string="Assignment Reason", help="Optional reason for this assignment")

    def action_assign(self):
        self.ensure_one()

        if self.assign_target == 'maintenance' and not self.maintenance_user_id:
            raise ValidationError(_("Please select a Maintenance user."))

        if self.assign_target == 'finance' and not self.finance_user_id:
            raise ValidationError(_("Please select a Finance user."))

        user = self.maintenance_user_id if self.assign_target == 'maintenance' else self.finance_user_id

        vals = {
            'assigned_user_id': user.id,
            'formally_assigned': True,
            'reason': self.reason or False,
        }
        progress_stage = self.env.ref('odoo_website_helpdesk.stage_progress', raise_if_not_found=False)
        if progress_stage and self.ticket_id.stage_id.name in ('Inbox', 'Draft'):
            vals['stage_id'] = progress_stage.id

        self.ticket_id.with_context(from_assignment=True).write(vals)

        return {
            'type': 'ir.actions.act_window_close',
            'effect': {
                'fadeout': 'slow',
                'message': _('Ticket Successfully Assigned!'),
                'type': 'rainbow_man',
            }
        }


# Wizard 1: Sales → Manager/DCEO
class HardwareEscalateWizard(models.TransientModel):
    _name = 'hardware.escalate.wizard'
    _description = 'Escalate to Manager/DCEO'

    ticket_id = fields.Many2one('ticket.helpdesk.hardware', required=True)
    reason = fields.Text("Reason", required=True)

    def action_escalate(self):
        self.ensure_one()
        self.ticket_id.write({
            'escalated': True,
            'escalated_by': self.env.user.id,
            'reason': self.reason,
        })
        return {
            'type': 'ir.actions.act_window_close',
            'effect': {
                'fadeout': 'slow',
                'message': _('Ticket Successfully Escalated!'),
                'type': 'rainbow_man',
            }
        }

# Wizard 2: Manager/DCEO → CEO
class HardwareEscalateToCEOWizard(models.TransientModel):
    _name = 'hardware.escalate.ceo.wizard'
    _description = 'Escalate to CEO'

    ticket_id = fields.Many2one('ticket.helpdesk.hardware', required=True)
    reason = fields.Text("Reason for CEO Escalation", required=True)

    def action_escalate_to_ceo(self):
        self.ensure_one()
        self.ticket_id.write({
            'escalated_to_dceo': True,
            'escalated_by': self.env.user.id,
            'reason': self.reason,
        })
        return {
            'type': 'ir.actions.act_window_close',
            'effect': {
                'fadeout': 'slow',
                'message': _('Ticket Successfully Escalated to CEO!'),
                'type': 'rainbow_man',
            }
        }