from odoo import models, fields, api, _

class GoodRecievingNote(models.Model):
    _name = 'mfc.good.recieving.note'
    _description = 'Material Inspection'
    _order = 'create_date  desc'

    name = fields.Char(string='Name', required=True, readonly=True)
    description = fields.Text(string='Description', readonly=True)
    recieved_by_id = fields.Many2one('res.partner', string='Recieved By', required=True,  readonly=True)
    date = fields.Date(string='Recieved Date', required=True, readonly=True)
    material_inspection_line_ids = fields.One2many('material.inspection.line.grn.mfc', 'material_inspection_id', string='Material Inspection Lines' , readonly=True)
    source = fields.Char(string='Source of Material', default='Manufacturing', readonly=True)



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


    def update_stock(self):
        StockQuant = self.env['stock.quant']
        
        # Use the default stock location (WH/Stock)
        location = self.env.ref('stock.stock_location_stock')
        
        for rec in self:
            for line in rec.material_inspection_line_ids:
                product = line.product_id
                quantity = line.quantity
                
                if not product or not quantity:
                    continue  # Skip if no product or quantity
                
                # Update the stock quant with the inspected quantity
                StockQuant._update_available_quantity(
                    product,               
                    location.id,           
                    quantity,              
                )

class MaterialInspectionLineGrn(models.Model):
    _name = 'material.inspection.line.grn.mfc'
    _description = 'Material Inspection Line for Good Recieving Note'

    product_id = fields.Many2one('product.product', string='Product')
    quantity = fields.Float(string='Quantity')
    material_inspection_id = fields.Many2one('mfc.good.recieving.note', string='Products',  ondelete='cascade', readonly=True)

    #  for the below how can i choose uoms based on the product selected
    #  i want to show only the uoms that are related to the product selected
    #  i want to show the uoms in the dropdown

    oum = fields.Many2one('uom.uom', string='UOM')
    tickness = fields.Float(string='Tickness')
    tickness_uom = fields.Many2one('uom.uom', string='UOM')
    width = fields.Float(string='Width')
    width_uom = fields.Many2one('uom.uom', string='UOM')
    length = fields.Float(string='Length')
    length_uom = fields.Many2one('uom.uom', string='UOM')



    @api.onchange('tickness', 'width', 'length', 'diameter')
    def _onchange_dimension_fields(self):
        # Example: Reset UOM field on change
        self.oum = False
        
        domain = []
        
        # If thickness is provided
        if self.tickness:
            domain.append(('category_id.name', '=', 'Thickness'))
        
        # If width or length is provided
        elif self.width or self.length:
            domain.append(('category_id.name', '=', 'Length'))
        
        # If diameter is provided
        elif self.diameter:
            domain.append(('category_id.name', '=', 'Diameter'))

        return {'domain': {'oum': domain}}
   
