from odoo import models, fields, api, _
from odoo.exceptions import UserError
class GoodRecievingNote(models.Model):
    _name = 'purchase.good.recieving.note'
    _description = 'Material Inspection'

    name = fields.Char(string='Name', required=True)
    description = fields.Text(string='Description')
    inspector_id = fields.Many2one('res.partner', string='Inspector', required=True)
    inspection_date = fields.Date(string='Inspection Date', required=True)
    material_inspection_line_ids = fields.One2many('material.inspection.line.grn', 'material_inspection_id', string='Material Inspection Lines')
    source = fields.Char(string='Source')
    is_updated = fields.Boolean(string='Stock Updated', default=False)

    # i want the product to be from the product template model
    # i want the inspector to be from the res.partner model
   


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
            rec.state = 'approved'
            title = "Material Inspection approved"
            message = f"Material Inspection {self.name} is Approved"
            users = self.env.ref("purchase.group_purchase_user").users
            for user in users:
                self.send_notification(message, user, title, model = self._name, res_id = self.id)
            self.env.user.notify_success(title=title, message=message)   

        


    def reject_inspection(self):
        for rec in self:
            rec.state = 'rejected'

            title = "Material Inspection failed"
            message = f"Material Inspection {self.name} is Failed please check"
            users = self.env.ref("purchase.group_purchase_user").users
            for user in users:
                self.send_notification(message, user, title, model = self._name, res_id = self.id)
            self.env.user.notify_success(title=title, message=message)   

    #  method to update the product quantity in the stock
    def update_stock(self):
        StockQuant = self.env['stock.quant']
        
        # Use the default stock location (WH/Stock)
        for rec in self:
            for line in rec.material_inspection_line_ids:
                product = line.product_id
                quantity = line.quantity
                location = line.location_id
                 
                if not product or not quantity:
                    continue  # Skip if no product or quantity
                

                if not location or len(location) != 1:
                    raise UserError(_("Invalid stock location selected!"))
                
                available_quantity = StockQuant._get_available_quantity(
                    product,               # Product
                    location,           # Location ID
                )
                
                current_total_price = product.standard_price * available_quantity
                new_total_price = line.total_price
                
                new_standard_price = (current_total_price + new_total_price) / (available_quantity + quantity) if available_quantity + quantity > 0 else 0.0
                # Update the product's standard price
                product.write({'standard_price': new_standard_price})
                
                
                # Update the stock quant with the inspected quantity
                StockQuant._update_available_quantity(
                    product,               # Product
                    location,           # Location ID
                    quantity,              # Quantity to add
                )
                line.is_updated = True
            rec.is_updated = True
            
            title = "GRN For Manufaturing is Created"
            message = f"Good Receiving Note {rec.name} has been created. please check it and post it."
            cost_Accountants = self.env.ref('stock.group_cost_Accountant').users
            for user in cost_Accountants:
                rec.send_notification(message, user, title, 'mfc.good.recieving.note', rec.id)
  
class MaterialInspectionLineGrn(models.Model):
    _name = 'material.inspection.line.grn'
    _description = 'Material Inspection Line for Good Recieving Note'

    product_id = fields.Many2one('product.product', string='Product')
    quantity = fields.Float(string='Quantity')
    unit_price = fields.Float(string='Unit Price')
    total_price = fields.Float(string='Total Price', compute='_compute_total_price', store=True)
    material_inspection_id = fields.Many2one('purchase.good.recieving.note', string='Products',  ondelete='cascade', readonly=True)
    result = fields.Selection([
        ('pass', 'Pass'),
        ('fail', 'Fail'),
    ], string='Result', compute='_compute_result', store=True)
    result_badge_color = fields.Char(compute='_compute_result_badge_color')
    result_display = fields.Html(compute='_compute_result_display', string="Inspection Result", sanitize=False)
    location_id =  fields.Many2one('stock.location', string='Location')
    is_updated = fields.Boolean(string='Stock Updated', default=False, readonly=True)
    #  compare the threshold with result amd make the result pass or fail based on the threshold it should be atleast 50% of the threshold to pass
    @api.depends('result')
    def _compute_result_badge_color(self):
        for rec in self:
            if rec.result == 'pass':
                rec.result_badge_color = 'background-color: #28a745; color: white;'  # Green
            elif rec.result == 'fail':
                rec.result_badge_color = 'background-color: #dc3545; color: white;'  # Red
            else:
                rec.result_badge_color = 'background-color: #6c757d; color: white;'  # Gray for undefined

    @api.depends('quantity', 'unit_price')
    def _compute_total_price(self):
        for rec in self:
            rec.total_price = rec.quantity * rec.unit_price if rec.quantity and rec.unit_price else 0.0
    
    @api.depends('result')
    def _compute_result_display(self):
        for rec in self:
            if rec.result == 'pass':
                rec.result_display = '<span style="display: inline-block; padding: 2px 7px; border-radius: 10px; background-color: #28a745; color: white;">Pass</span>'
            elif rec.result == 'fail':
                rec.result_display = '<span style="display: inline-block; padding: 2px 7px; border-radius: 10px; background-color: #dc3545; color: white;">Fail</span>'
            else:
                rec.result_display = '<span style="display: inline-block; padding: 2px 7px; border-radius: 10px; background-color: #6c757d; color: white;">N/A</span>'


