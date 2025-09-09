from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class LostItems(models.Model):
    _name = 'lost.items'
    _description = 'Store Requisition'
    # i want to log the user who created the record and all the changes made to the record
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'


    name = fields.Char(string="Requisition Reference", default="New", readonly=True, copy=False)
    department_id = fields.Many2one('hr.department', string='Department', store=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', compute='_compute_manager', store=True)
    requisition_line_ids = fields.One2many('lost.items.line', 'requisition_id', string='Lost Items Lines', required=True)
    reason = fields.Text(string='Reason For Lost', required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('requested', 'Requested'),
        ('approved', 'Approved'),
        ('refused', 'Refused')
    ], string='Status', readonly=True, copy=False, index=True, default='draft')
    category = fields.Selection([
        ('fixed', 'Fixed'),
        ('nonfixed', 'Non-Fixed'),
    ], string='Category', default="fixed", required=True)
    is_creator = fields.Boolean(string="Is Creator", compute="_compute_is_creator", store=False)
    is_manager = fields.Boolean(
        string='Is Manager',
        compute='_compute_is_manager',
        store=False
    )
    # i want the requestor_id and that person should be a person who created the record
    requestor_id = fields.Many2one('hr.employee', string='Requestor', default=lambda self: self.env.user.employee_id, readonly=True)

    # requestor should be in employee model otherwise it should return error
    @api.constrains('requestor_id')
    def _check_requestor_id(self):
        for rec in self:
            if not rec.requestor_id:
                raise ValidationError("You must be an employee to make a request! contact the system administrator")

    # if no manager_id it should return error
    @api.constrains('manager_id')
    def _check_manager_id(self):
        for rec in self:
            if not rec.manager_id:
                raise ValidationError("Manager is not set for this department contact the system administrator")
    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('lost.items') or 'New'
        return super(LostItems, self).create(vals)




    #  if state is in approved state it cannot be deleted
    def unlink(self):
        for record in self:
            if record.state == 'approved':
                raise ValidationError("You cannot delete a record that is already approved")
        return super(LostItems, self).unlink()

    @api.depends('department_id')
    def _compute_manager(self):
        for rec in self:
            rec.manager_id = rec.department_id.manager_id

    @api.depends('create_uid')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid.id == self.env.user.id

    @api.depends('manager_id')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = record.manager_id.user_id.id == self.env.uid


    # there must be atleast requisition_line_ids
    @api.constrains('requisition_line_ids')
    def _check_requisition_line_ids(self):
        for rec in self:
            if not rec.requisition_line_ids:
                raise ValidationError("There must be atleast one requisition line")
            if rec.requisition_line_ids.filtered(lambda x: x.product_qty <= 0):
                raise ValidationError("Quantity must be greater than zero")



    @api.model
    def send_notification(self, message, user, title, model,res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    def action_make_request(self):
        for record in self:
            record.state = 'requested'
            service_manager = record.manager_id.user_id
            title = "Lost Item Registration arrived"
            message = f"{record.name} Requested some products"
            self.send_notification(message, service_manager, title, model = self._name, res_id = self.id)



    def action_dept_approve(self):
        for record in self:
        
            record.state = 'approved'
            store_keeper = self.env.ref("store.group_stock_keeper").users
            title = "Store Request Approved by department"
            message = f"Strore Request for {record.name} has been approved."
            for user in store_keeper:
                self.send_notification(message = message, user = user, title = title, model = self._name, res_id = self.id) 
                user.notify_success(title=title, message=message)

                    # 🔹 Create a new LostItemsHandle record (with sudo)
        lost_item = self.env['lost.items.handle'].sudo().create({
            'name': record.id,  
            'department_id': record.department_id.id,
            'manager_id': record.manager_id.id,
            'reason': 'Auto-generated due to department approval',
            'requestor_id': record.requestor_id.id,
        })

        # 🔹 Log the change in chatter
        lost_item.message_post(
            body=f"Lost item record created for {record.name} by {self.env.user.name}",
            subtype_xmlid="mail.mt_comment"
        )


        for line in record.requisition_line_ids:
            self.env['lost.items.line.handle'].sudo().create({
                'requisition_id': lost_item.id,
                'product_id': line.product_id.id,
                'product_qty': line.product_qty,
                'product_uom_id': line.product_uom_id.id,
                'price_unit': line.price_unit,
                'total_price': line.total_price,
            })


        lost_item.message_post(body="Lost item details added.", subtype_xmlid="mail.mt_comment")

        


    def action_dept_refuse(self):
        for record in self:
            record.state = 'refused'
            store_keeper = self.env.ref("store.group_stock_keeper").users
            title = "Store Request Refused by department"
            message = f"Strore Request for {record.name} has been refused."
            for user in store_keeper:
                self.send_notification(message = message, user = user, title = title, model = self._name, res_id = self.id) 
                user.notify_success(title=title, message=message)

    # def action_store_approve(self):
    #     for record in self:
    #         record.state = 'approved'
    #         title = "Store Request Approved by Store Keeper"
    #         message = f"Strore Request for {record.employee_id.name} has been approved."
    #         self.send_notification(message, record.employee_id.user_id, title, model = self._name, res_id = self.id)
    
    # def action_store_refused(self):
    #     for record in self:
    #         record.state = 'refused'
    #         title = "Store Request Refused by Store Keeper"
    #         message = f"Strore Request for {record.employee_id.name} has been refused."
    #         self.send_notification(message, record.employee_id.user_id, title, model = self._name, res_id = self.id)




class LostItemsLine(models.Model):
    _name = 'lost.items.line'
    _description = 'lost items Line'

    requisition_id = fields.Many2one(
        'lost.items',
        string='Requisition Reference',
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        required=True
    )
    price_unit = fields.Float(related='product_id.lst_price', string="Price", readonly=True)

    total_price = fields.Float(
        string='Total Price',
        compute='_compute_total_price',
        store=True
    )
    product_qty = fields.Float(
        string='Quantity',
        default=1,
        required=True
    )
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measurements')

    @api.depends('product_qty', 'price_unit')
    def _compute_total_price(self):
        for rec in self:
            rec.total_price = rec.product_qty * rec.price_unit