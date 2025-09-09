from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime, time

class MaterialInspection(models.Model):
    _name = 'material.inspection'
    _description = 'Material Inspection'

    name = fields.Char(string='Name', required=True)
    description = fields.Text(string='Description')
    inspector_id = fields.Many2one('res.partner', string='Inspector')
    inspection_date = fields.Date(string='Inspection Date')
    requested_date = fields.Date(string='Requested Date', readonly=True)    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], string='Status', default='draft', required=True)
    material_inspection_line_ids = fields.One2many('material.inspection.line', 'material_inspection_id', string='Material Inspection Lines')

    # in material_inspection_line_ids numeric values quantity_approval negative it should return error
    @api.constrains('material_inspection_line_ids')
    def _check_quantity_approval(self):
        for line in self.material_inspection_line_ids:
            if line.quantity_approval < 0:
                raise UserError("Quantity Approval cannot be negative")
            if line.quantity_rejection < 0:
                raise UserError("Quantity Approval cannot be negative")
            if line.quantity < 0:
                raise UserError("Quantity Approval cannot be negative")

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



    def approve_inspection(self):
        for rec in self:
            # i first want to check if the inspection_date and inspection_by  is set before approving
            if not rec.inspection_date:
                raise UserError("Please set the Inspection Date")
            if not rec.inspector_id:
                raise UserError("Please set the Inspector")

            for line in rec.material_inspection_line_ids:
                if line.result == 'fail':
                    raise UserError("Material Inspection Line is Fail, Please check and approve")

            rec.state = 'approved'
            title = "Material Inspection approved"
            message = f"Material Inspection {self.name} is Approved"
            users = self.env.ref("purchase.group_purchase_user").users
            for user in users:
                self.send_notification(message, user, title, model = self._name, res_id = self.id)
            self.env.user.notify_success(title=title, message=message)   


    
        # i want to create purchase.good.recieving.note from here and pass the values of the material inspection to the good recieving note
        material_inspection = self.env['purchase.good.recieving.note'].create({
            'name': f" Good Reciving from {self.name}",
            'inspector_id': self.inspector_id.id,
            'inspection_date': self.inspection_date,
            'source': "Purchase Inspection"
           
        })
        for line in self.material_inspection_line_ids:
            self.env['material.inspection.line.grn'].create({
                'product_id': line.product_id.id,
                'quantity': line.quantity,
                'unit_price': line.unit_price,
                'result': line.result,
                'material_inspection_id': material_inspection.id
            })

    def reject_inspection(self):
        for rec in self:
            if not rec.description:
                raise UserError("Please set description before moving on")

            rec.state = 'rejected'

            title = "Material Inspection failed"
            message = f"Material Inspection {self.name} is Failed please check"
            users = self.env.ref("purchase.group_purchase_user").users
            for user in users:
                self.send_notification(message, user, title, model = self._name, res_id = self.id)
            self.env.user.notify_success(title=title, message=message) 

 

  

class MaterialInspectionLine(models.Model):
    _name = 'material.inspection.line'
    _description = 'Material Inspection Line'


    product_id = fields.Many2one('product.product', string='Product')
    quantity = fields.Float(string='Quantity')
    unit_price = fields.Float(string='Unit Price', readonly=True)
    total_price = fields.Float(string='Total Price', compute='_compute_total_price', store=True, readonly=True)
    quantity_approval = fields.Float(string='Quantity Approval')
    quantity_rejection = fields.Float(string='Quantity Rejection', compute='_compute_quantity_rejection', store=True, readonly=True)
    material_inspection_id = fields.Many2one('material.inspection', string='Material Inspection',  ondelete='cascade', readonly=True)
    result = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail'),
    ], string='Result', compute='_compute_result', store=True)
    result_badge_color = fields.Char(compute='_compute_result_badge_color')
    result_display = fields.Html(compute='_compute_result_display', string="Result", sanitize=False)
    
    overage = fields.Boolean(string='Overage')
    shortage = fields.Boolean(string='Shortage')
    spec_differences = fields.Boolean(string='Spec Differences')
    description = fields.Text(string='Description')
    
    @api.depends('quantity', 'unit_price')
    def _compute_total_price(self):
        for record in self:
            if record.quantity and record.unit_price:
                record.total_price = record.quantity * record.unit_price
            else:
                record.total_price = 0.0
    
    #  compare the threshold with result amd make the result pass or fail based on the threshold it should be atleast 50% of the threshold to pass
    @api.depends('overage', 'shortage', 'spec_differences')
    def _compute_result(self):
        for record in self:
            if record.overage == False and record.shortage == False and record.spec_differences == False:
                record.result = 'pass'
            else:
                record.result = 'fail'
       
    @api.depends('quantity_approval', 'quantity')
    def _compute_quantity_rejection(self):
        for record in self:
            record.quantity_rejection = record.quantity - record.quantity_approval
    @api.onchange('quantity_approval')
    def onchange_quantity_approval(self):
        if self.quantity_approval > self.quantity:
            raise UserError("Quantity Approval cannot be greater than Quantity")
        if self.quantity_approval < 0:
            raise UserError("Quantity Approval cannot be negative")
        if self.quantity_approval == 0:
            self.result = 'fail'

    @api.depends('result')
    def _compute_result_badge_color(self):
        for rec in self:
            if rec.result == 'pass':
                rec.result_badge_color = 'background-color: #28a745; color: white;'  # Green
            elif rec.result == 'fail':
                rec.result_badge_color = 'background-color: #dc3545; color: white;'  # Red
            else:
                rec.result_badge_color = 'background-color: #6c757d; color: white;'  # Gray for undefined


    @api.depends('result')
    def _compute_result_display(self):
        for rec in self:
            if rec.result == 'pass':
                rec.result_display = '<span style="display: inline-block; padding: 2px 7px; border-radius: 10px; background-color: #28a745; color: white;">Pass</span>'
            elif rec.result == 'fail':
                rec.result_display = '<span style="display: inline-block; padding: 2px 7px; border-radius: 10px; background-color: #dc3545; color: white;">Fail</span>'
            else:
                rec.result_display = '<span style="display: inline-block; padding: 2px 7px; border-radius: 10px; background-color: #6c757d; color: white;">N/A</span>'



    