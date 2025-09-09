from odoo import models, fields, api

class Contract(models.Model):
    _name = 'contract.management'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Contract Management'

    name = fields.Char(string='Contract Name', required=True, tracking=True, default='New')
    contract_title = fields.Char(string='Contract Title', required=True, tracking=True)
    client_id = fields.Many2one('res.partner', string='Client Name', required=True, tracking=True)
    project_manager = fields.Many2one('res.users', string='Project Manager', required=True, tracking=True)
    signing_date = fields.Date(string='Signing Date', required=True, tracking=True)
    start_date = fields.Date(string='Start Date', required=True, tracking=True)
    end_date = fields.Date(string='End Date', required=True, tracking=True)
    total_contract_value = fields.Float(string='Total Contract Value', required=True, tracking=True)
    payment_terms = fields.Many2one('account.payment.term', string='Payment Terms', required=True, tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('terminated', 'Terminated')
    ], string='Status', default='draft', tracking=True, required=True)
    attachment_ids = fields.Many2many('ir.attachment', string='Attachments')
    
    
    @api.model
    def create(self, vals):
        if 'name' not in vals or vals['name'] == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('contract.management') or 'New'
        return super(Contract, self).create(vals)
    
    
    def action_set_active(self):
        for record in self:
            if record.state == 'draft':
                record.state = 'active'
            else:
                raise ValueError("Only contracts in 'Draft' state can be set to 'Active'.")
    
    def action_set_completed(self):
        for record in self:
            if record.state == 'active':
                record.state = 'completed'
            else:
                raise ValueError("Only contracts in 'Active' state can be marked as 'Completed'.")
        
    def action_set_terminated(self):
        for record in self:
            if record.state in ['draft', 'active']:
                record.state = 'terminated'
            else:
                raise ValueError("Only contracts in 'Draft' or 'Active' state can be 'Terminated'.")
        
    def action_set_draft(self):
        for record in self:
            if record.state in ['completed', 'terminated']:
                record.state = 'draft'
            else:
                raise ValueError("Only contracts in 'Completed' or 'Terminated' state can be reset to 'Draft'.")
    

   
   
   