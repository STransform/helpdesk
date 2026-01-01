from odoo import fields, models

class ResPartner(models.Model):
    _inherit = 'res.partner'

    location_id = fields.Many2one('ticket.location', string='Location')
    username = fields.Char(string='Username (Finance)')
    bank_account = fields.Char(string='Bank Account Number')
    kit_number = fields.Char(string='Kit Number')
    any_desk_address = fields.Char(string='AnyDesk Address')
    phone=fields.Char(string='Phone', help='Contact Number')
    kit_type_id = fields.Many2one('ticket.kit.type', string='Kit Type')
    
    # Software Support Fields
    company_name = fields.Char(string='Company Name')
    project_type = fields.Selection([
        ('in_house', 'In-House Project'),
        ('outsourced', 'Outsourced Project')
    ], string='Project Type')
    project_module_names = fields.Char(string='Project / Module Names')
    tenant_id = fields.Char(string='Project ID')
    support_type = fields.Selection([
        ('nid', 'NID Support'),
        ('cloud', 'Cloud Services'),
        ('software', 'Software Support'),
        ('software', 'Software Support'),
        ('hardware', 'Hardware Support'),
    ], string='Support Type', default='nid', help="Selected support service type for this user.")