# -*- coding: utf-8 -*-
################################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2024-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Bhagyadev KP (<https://www.cybrosys.com>)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
################################################################################
from odoo import fields, models,api, _
import logging
_logger = logging.getLogger(__name__)
from odoo.exceptions import UserError


class TicketStage(models.Model):
    """Stage Ticket model """
    _name = 'ticket.stage'
    _description = 'Ticket Stage'
    _order = 'sequence, id'
    _fold_name = 'fold'

    name = fields.Char('Name', help='Name of the ticket stage')
    active = fields.Boolean(string='Active', default=True, help='Active option'
                                                                'for ticket '
                                                                'stage.')
    sequence = fields.Integer(string='Sequence', default=50,
                              help='Sequence number of the ticket stage.')
    closing_stage = fields.Boolean('Closing Stage', default=False,
                                   help='Closing stage of the ticket.')
    cancel_stage = fields.Boolean('Cancel Stage', default=False,
                                  help='Cancel stage of the ticket.')
    starting_stage = fields.Boolean('Start Stage', default=False,
                                    help='Starting Stage of the ticket.')
    folded = fields.Boolean('Folded in Kanban', default=False,
                            help='Folded Stage of the ticket.')
    template_id = fields.Many2one('mail.template',
                                  help='Templates', string='Template',
                                  domain="[('model', '=', 'ticket.helpdesk')]")
    group_ids = fields.Many2many('res.groups', help='Group', string='Groups')
    fold = fields.Boolean(string='Fold', help='Folded option in ticket.')

    def unlink(self):
        """Unlinking Function to unlink the stage"""
        for rec in self:
            # Block deletion of 'Draft' stage
            if rec.name == "Draft":
                raise UserError(_("Cannot Delete This Stage"))

            # Find tickets using this stage
            tickets = self.env['ticket.helpdesk'].search([('stage_id', '=', rec.id)])
            if tickets:
                # Move tickets to Draft stage before deletion
                draft_stage = self.env['ticket.stage'].search([('name', '=', 'Draft')], limit=1)
                if not draft_stage:
                    raise UserError(_("Draft stage not found. Cannot delete stage."))
                tickets.write({'stage_id': draft_stage.id})

        # Now safe to delete
        return super(TicketStage, self).unlink()
    @api.model
    def ensure_done_stage_is_closing(self):
        """Ensure the 'Done' stage is marked as closing."""
        done_stage = self.search([('name', '=', 'Done')], limit=1)
        if done_stage and not done_stage.closing_stage:
            done_stage.closing_stage = True
            _logger.info("Updated 'Done' stage to be a closing stage.")
        closed_stage = self.search([('name', '=', 'Closed')], limit=1)
        if closed_stage and closed_stage.closing_stage:
            closed_stage.closing_stage = False
            _logger.info("Removed 'Closing' status from 'Closed' stage.")