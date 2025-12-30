
# from odoo import fields, models

# class ProjectTask(models.Model):
#     _inherit = 'project.task'

#     ticket_id = fields.Many2one(
#         'ticket.helpdesk.software',
#         string='Software Support Ticket',
#         ondelete='cascade',
#         readonly=True,
#         index=True
#     )
#     software_ticket_ids = fields.One2many(
#         'ticket.helpdesk.software', 
#         'project_task_id', 
#         string='Software Tickets'
#     )