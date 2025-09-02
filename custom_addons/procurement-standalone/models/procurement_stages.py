from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class ProcurementStage(models.Model):
    _name = 'procurement.stage'
    _description = 'Procurement Stage'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Stage Name', default="New", required=True)
    prodtypes_info = fields.Text(string='Method Info', compute='_compute_prodtypes_info', store=True)
    prodtype_id = fields.Many2one(
        'purchase.methods.prodtypes',
        string="Product Type",
        domain="[('method_id', '=', procurement_method)]",
        required=True
    )

    max_price_limit = fields.Float(
        string="Maximum Price Limit",
        compute="_compute_max_price_limit",
        store=True
    )
    # bid_types = fields.Many2one('bid.types', string='Bid Types')
    procurement_method = fields.Many2one('purchase.method.custom', string='Procurement Method', required=True)
    request_ids = fields.Many2many('purchase.requisition.custom', string="Batch Procurements",  domain=[('state', '=', 'approved')])
    request_ceo_ids = fields.Many2many('purchase.requisition.ceo', string="Batch Procurements", domain=[('state', '=', 'approved')])
    reason_for_selection = fields.Text(string='Reason for Selection', required=True)
    refusal_reason = fields.Text(string="Refusal Reason", readonly=True, track_visibility='onchange')
    total_estimated_amount = fields.Float(
        string="Total Estimated Amount",
        compute="_compute_total_estimated_amount",
        store=True
    )
    state = fields.Selection(
        string='State',
        selection=[('draft', 'Draft'),('processing', 'Processing'), ('approved', 'Approved'), ('rejected', 'Rejected')],
        default='draft',
        store=True,
    )
    is_creator = fields.Boolean(string="Is Creator", compute='_compute_is_creator')



    @api.onchange('procurement_method')
    def _onchange_procurement_method(self):
        if self.procurement_method:
            # Trigger the domain update for the prodtype_id field
            self.prodtype_id = False 

    @api.constrains('total_estimated_amount', 'max_price_limit')
    def _check_total_estimated_amount(self):
        for record in self:
            if record.total_estimated_amount > record.max_price_limit:
                raise ValidationError(f"Total estimated amount cannot exceed the maximum price limit. Maximun is {record.max_price_limit}, but you have {record.total_estimated_amount}, Try Changing the method or decrease purchases")

    @api.model
    def create(self, vals):
        if not vals.get('name'):
            last_record = self.search([], order="id desc", limit=1)
            last_number = 0
            if last_record and last_record.name.startswith('PM'):
                last_number = int(last_record.name[2:])  
            
           
            new_name = 'PM' + str(last_number + 1).zfill(4)  
            vals['name'] = new_name  

        return super(ProcurementStage, self).create(vals)
    # @api.model
    # def create(self, vals):
    #     if vals.get('name', 'New') == 'New':
    #         vals['name'] = self.env['ir.sequence'].next_by_code('procurement.stage') or '/'
    #     return super().create(vals)


    @api.depends('procurement_method')
    def _compute_prodtypes_info(self):
        for record in self:
            if record.procurement_method:
                # Fetch related product types
                product_types = record.procurement_method.prodtype_ids
                # Format them as text
                record.prodtypes_info = "\n".join(
                    f"{ptype.name}: {ptype.max_price_limit}" for ptype in product_types
                )
            else:
                record.prodtypes_info = ''


    @api.depends('request_ids', 'request_ceo_ids')
    def _compute_total_estimated_amount(self):
        for record in self:
            total = sum(record.request_ids.mapped('total_estimated_amount')) + \
                    sum(record.request_ceo_ids.mapped('total_estimated_amount'))
            record.total_estimated_amount = total


    # i want to set max_price_limit based on the selected product type
    @api.depends('prodtype_id')
    def _compute_max_price_limit(self):
        for record in self:
            record.max_price_limit = record.prodtype_id.max_price_limit

    @api.model
    def send_notification(self, message, user, title,model,res_id):
        """
        Send a notification to a specific user.
        
        Args:
            message (str): The notification message
            user (res.users): The user to notify
            title (str): The notification title
            model (str): The model name
            res_id (int): The record ID
        """
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model':model,
            'action_res_id': res_id
        })



    def action_submit_plan(self):
            for record in self:
                record.state = 'processing'
                
                # for notification
                ceo = self.env.ref("purchase.group_ceo").users
                title = "Procurement Method request is Submitted"
                message = f"Procurement plan for {self.name} is submitted"
                for user in ceo:
                    self.send_notification(message, user, title, model = self._name, res_id = self.id)


    
    def action_by_ceo_request_approval(self):
        for record in self:
            # Approve the current procurement plan
            record.state = 'approved'

            # Send notification
            title = f"Procurement {record.name} Approved"
            message = f"Procurement request {record.name} is Approved by CEO"
            user = record.create_uid

            record.send_notification(
                message=message,
                user=user,
                title=title,
                model=record._name,
                res_id=record.id
            )
            record.env.user.notify_success(title=title, message=message)


    def action_by_ceo_refuse_request(self):
            """ Open the refusal reason wizard. """
            return {
                'type': 'ir.actions.act_window',
                'name': 'Refuse Request',
                'res_model': 'procurement.plan.refusal.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'active_model': self._name,  
                    'active_id': self.id,  
                },
            }

    @api.depends('create_uid')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid == self.env.user
