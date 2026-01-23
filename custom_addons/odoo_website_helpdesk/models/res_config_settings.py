
from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    """Inheriting the res config settings model"""
    _inherit = 'res.config.settings'

    show_create_task = fields.Boolean(
        string="Create Tasks",
        config_parameter='odoo_website_helpdesk.show_create_task',
        help='Enable this option to allow users to create tasks directly from the helpdesk module.'
    )

    # KEEP THE FIELD (optional) – but NO group
    show_category = fields.Boolean(
        string="Category",
        config_parameter='odoo_website_helpdesk.show_category',
        help='Enable this option to display the category field in the helpdesk tickets.'
        # REMOVED: implied_group='odoo_website_helpdesk.group_show_category'
    )

    product_website = fields.Boolean(
        string="Product On Website",
        config_parameter='odoo_website_helpdesk.product_website',
        help='Product on website'
    )

    auto_close_ticket = fields.Boolean(
        string="Auto Close Ticket",
        config_parameter='odoo_website_helpdesk.auto_close_ticket',
        help='Auto Close ticket'
    )

    no_of_days = fields.Integer(
        string="No Of Days",
        config_parameter='odoo_website_helpdesk.no_of_days',
        help='No of Days'
    )

    closed_stage_id = fields.Many2one(
        'ticket.stage',
        string='Closing stage',
        config_parameter='odoo_website_helpdesk.closed_stage_id',
        help='Closing Stage of the ticket.'
    )

    reply_template_id = fields.Many2one(
        'mail.template',
        domain="[('model', '=', 'ticket.helpdesk')]",
        config_parameter='odoo_website_helpdesk.reply_template_id',
        help='Reply Template of the helpdesk ticket.'
    )

    helpdesk_menu_show = fields.Boolean(
        'Helpdesk Menu',
        config_parameter='odoo_website_helpdesk.helpdesk_menu_show',
        help='Helpdesk menu'
    )

    # External Project Management Integration
    external_project_url = fields.Char(
        string="External Project URL",
        config_parameter='odoo_website_helpdesk.external_project_url',
        default='http://172.10.12.208:3335'
    )
    external_project_db = fields.Char(
        string="External DB Name",
        config_parameter='odoo_website_helpdesk.external_project_db',
        default='otech_testing_3'
    )
    external_project_user = fields.Char(
        string="External Username",
        config_parameter='odoo_website_helpdesk.external_project_user',
        default='admin'
    )
    external_project_password = fields.Char(
        string="External Password",
        config_parameter='odoo_website_helpdesk.external_project_password',
        help="Password or API Key for external connection"
    )

    @api.onchange('closed_stage_id')
    def _onchange_closed_stage_id(self):
        """Set only one stage as closing stage."""
        if self.closed_stage_id:
            stage = self.closed_stage_id
            # Unset others
            self.env['ticket.stage'].search([('id', '!=', stage.id)]).write({'closing_stage': False})
            stage.closing_stage = True

 