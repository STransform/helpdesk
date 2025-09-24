from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class LostItems(models.Model):
    _name = 'lost.items'
    _description = 'Lost Items'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'

    name = fields.Char(string="Lost Item Reference", default=lambda self: _('New'), readonly=True, copy=False, help="Reference number of lost item")
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, default=lambda self: self._get_employee(), readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', compute='_compute_department_id', store=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', compute='_compute_manager_id', store=True)
    lost_item_line_ids = fields.One2many('lost.items.line', 'lost_item_id', string='Lost Item Lines', required=True)
    reason = fields.Text(string='Reason For Loss', required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('requested', 'Requested'),
        ('dept_approved', 'Department Approved'),
        ('dept_refused', 'Department Refused'),
        ('store_approved', 'Store Approved'),
        ('store_refused', 'Store Refused'),
        ('dceo_approved', 'DCEO Approved'),
        ('dceo_refused', 'DCEO Refused'),
        ('approved', 'Approved'),
        ('refused', 'Refused')
    ], string='Status', readonly=True, copy=False, index=True, default='draft')
    category = fields.Selection([
        ('fixed', 'Fixed'),
        ('nonfixed', 'Non-Fixed'),
    ], string='Category', default="fixed", required=True)
    is_creator = fields.Boolean(string="Is Creator", compute="_compute_is_creator", store=False)
    is_manager = fields.Boolean(string='Is Manager', compute='_compute_is_manager', store=False)
    
    requestor_id = fields.Many2one(
        'hr.employee', 
        string='Requestor', 
        default=lambda self: self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1) or False, 
        readonly=True
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Automatically generate a reference number for new lost item."""
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('lost.item') or _('New')
        return super(LostItems, self).create(vals_list)

    def _get_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)

    @api.constrains('requestor_id')
    def _check_requestor_id(self):
        for rec in self:
            if not rec.requestor_id and not self.env.user.has_group('base.group_system'):
                raise ValidationError("You must be an employee to report a lost item! Contact the system administrator.")

    @api.constrains('manager_id')
    def _check_manager_id(self):
        for rec in self:
            if not rec.manager_id:
                raise ValidationError("Manager is not set for this department. Contact the system administrator.")

    @api.constrains('lost_item_line_ids')
    def _check_lost_item_line_ids(self):
        for rec in self:
            if not rec.lost_item_line_ids:
                raise ValidationError("There must be at least one lost item line.")
            if rec.lost_item_line_ids.filtered(lambda x: x.quantity_lost <= 0):
                raise ValidationError("Quantity must be greater than zero.")

    @api.depends('employee_id')
    def _compute_department_id(self):
        for record in self:
            record.department_id = record.employee_id.department_id if record.employee_id else False
    
    @api.depends('employee_id')
    def _compute_manager_id(self):
        for rec in self:
            rec.manager_id = rec.employee_id.parent_id if hasattr(rec.employee_id, 'parent_id') else False


    @api.depends('create_uid')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid.id == self.env.user.id

    @api.depends('manager_id')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = bool(record.manager_id and record.manager_id.user_id and record.manager_id.user_id.id == self.env.uid)

    def unlink(self):
        for record in self:
            if record.state == 'approved':
                raise ValidationError("You cannot delete a lost item record that is already approved.")
        return super(LostItems, self).unlink()

    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    def action_make_request(self):
        for record in self:
            if record.state != 'draft':
                raise ValidationError("Only draft lost item reports can be submitted.")
            record.state = 'requested'
            service_manager = record.manager_id.user_id
            title = "Lost Item Report Submitted"
            message = f"{record.name} reported some lost items."
            self.send_notification(message, service_manager, title, model=self._name, res_id=record.id)
            record.message_post(body=f"Lost item report {record.name} submitted.", subtype_xmlid="mail.mt_comment")

    def action_dept_approve(self):
        for record in self:
            if record.state != 'requested':
                raise ValidationError("Only requested lost item reports can be approved by the department.")
            # if not self.env.user.has_group('your_module.group_department_manager'):
            #     raise ValidationError("Only department managers can approve this lost item report.")
            record.state = 'dept_approved'
            try:
                store_keepers = self.env.ref("store.group_stock_keeper").users
            except ValueError:
                store_keepers = self.env['res.users']
            title = "Lost Item Report Approved by Department"
            message = f"Lost item report for {record.name} has been approved."
            for user in store_keepers:
                self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                user.notify_success(title=title, message=message)
            record.message_post(body=f"Lost item report {record.name} approved by department.", subtype_xmlid="mail.mt_comment")

    def action_dept_refuse(self):
        for record in self:
            if record.state != 'requested':
                raise ValidationError("Only requested lost item reports can be refused by the department.")
            record.state = 'dept_refused'
            employee = record.employee_id.user_id
            title = "Lost Item Report Refused by Department"
            message = f"Lost item report for {record.name} has been refused."
            self.send_notification(message, employee, title, model=self._name, res_id=record.id)
            try:
                store_keepers = self.env.ref("store.group_stock_keeper").users
                for user in store_keepers:
                    self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                    user.notify_success(title=title, message=message)
            except ValueError:
                pass
            record.message_post(body=f"Lost item report {record.name} refused by department.", subtype_xmlid="mail.mt_comment")

    def action_store_approve(self):
        for record in self:
            if record.state != 'dept_approved':
                raise ValidationError("Only department-approved lost item reports can be approved by the store.")
            record.state = 'store_approved'
            title = "Lost Item Report Approved by Store Keeper"
            message = f"Lost item report for {record.name} has been approved."
            try:
                dceo_users = self.env.ref("user_group.group_dceo").users
            except ValueError:
                dceo_users = self.env['res.users']
            for user in dceo_users:
                self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                user.notify_success(title=title, message=message)
            record.message_post(body=f"Lost item report {record.name} approved by store.", subtype_xmlid="mail.mt_comment")

    def action_store_refuse(self):
        for record in self:
            if record.state != 'dept_approved':
                raise ValidationError("Only department-approved lost item reports can be refused by the store.")
            record.state = 'store_refused'
            title = "Lost Item Report Refused by Store Keeper"
            message = f"Lost item report for {record.name} has been refused."
            employee = record.employee_id.user_id
            self.send_notification(message, employee, title, model=self._name, res_id=record.id)
            record.message_post(body=f"Lost item report {record.name} refused by store.", subtype_xmlid="mail.mt_comment")

    def action_dceo_approve(self):
        for record in self:
            if record.state != 'store_approved':
                raise ValidationError("Only store-approved lost item reports can be approved by DCEO.")
            record.state = 'dceo_approved'
            title = "Lost Item Report Approved by DCEO"
            message = f"Lost item report for {record.name} has been approved."
            try:
                ceo_users = self.env.ref("user_group.group_ceo").users
            except ValueError:
                ceo_users = self.env['res.users']
            for user in ceo_users:
                self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                user.notify_success(title=title, message=message)
            record.message_post(body=f"Lost item report {record.name} approved by DCEO.", subtype_xmlid="mail.mt_comment")

    def action_dceo_refuse(self):
        for record in self:
            if record.state != 'store_approved':
                raise ValidationError("Only store-approved lost item reports can be refused by DCEO.")
            record.state = 'dceo_refused'
            title = "Lost Item Report Refused by DCEO"
            message = f"Lost item report for {record.name} has been refused."
            try:
                store_keepers = self.env.ref("store.group_stock_keeper").users
                for user in store_keepers:
                    self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                    user.notify_success(title=title, message=message)
            except ValueError:
                pass
            employee = record.employee_id.user_id
            self.send_notification(message, employee, title, model=self._name, res_id=record.id)
            record.message_post(body=f"Lost item report {record.name} refused by DCEO.", subtype_xmlid="mail.mt_comment")

    def action_approve(self):
        for record in self:
            if record.state != 'dceo_approved':
                raise ValidationError("Only DCEO-approved lost item reports can be fully approved.")
            record.state = 'approved'
            employee = record.employee_id.user_id
            title = "Lost Item Report Approved"
            message = f"Lost item report for {record.name} has been approved."
            self.send_notification(message, employee, title, model=self._name, res_id=record.id)

            # Create a new LostItemsHandle record
            lost_item_handle = self.env['lost.items.handle'].create({
                'name': "H-" + record.name,
                'lost_item_id': record.id,
                'employee_id': record.employee_id.id,
                'department_id': record.department_id.id,
                'manager_id': record.manager_id.id,
                'reason': 'Auto-generated due to final approval',
                # 'requestor_id': record.requestor_id.id,
            })

            # Log the change in chatter
            lost_item_handle.message_post(
                body=f"Lost item record created for {record.name} by {self.env.user.name}",
                subtype_xmlid="mail.mt_comment"
            )

            # Create related LostItemsLineHandle records
            for line in record.lost_item_line_ids:
                self.env['lost.items.line.handle'].create({
                    'lost_item_handle_id': lost_item_handle.id,
                    'product_id': line.product_id.id,
                    'quantity_lost': line.quantity_lost,
                    # 'quantity_lost': line.quantity_lost,
                    'product_uom_id': line.product_uom_id.id,
                    'price_unit': line.price_unit,
                    'total_price': line.total_price,
                })

            lost_item_handle.message_post(body="Lost item details added.", subtype_xmlid="mail.mt_comment")
            record.message_post(body=f"Lost item report {record.name} fully approved.", subtype_xmlid="mail.mt_comment")

    def action_refuse(self):
        for record in self:
            if record.state not in ['dceo_approved', 'store_approved', 'dept_approved', 'requested']:
                raise ValidationError("Only requested, department-approved, store-approved, or DCEO-approved lost item reports can be refused.")
            record.state = 'refused'
            title = "Lost Item Report Refused"
            message = f"Lost item report for {record.name} has been refused."
            employee = record.employee_id.user_id
            self.send_notification(message, employee, title, model=self._name, res_id=record.id)
            try:
                store_keepers = self.env.ref("store.group_stock_keeper").users
                for user in store_keepers:
                    self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                    user.notify_success(title=title, message=message)
            except ValueError:
                pass
            record.message_post(body=f"Lost item report {record.name} refused.", subtype_xmlid="mail.mt_comment")

class LostItemsLine(models.Model):
    _name = 'lost.items.line'
    _description = 'Lost Item Line'

    lost_item_id = fields.Many2one(
        'lost.items',
        string='Lost Item Reference',
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        required=True,
        domain="[('id', 'in', allowed_product_ids)]"
    )
    allowed_product_ids = fields.Many2many('product.product', string="Allowed Products", compute="_compute_allowed_products", store=False)
    available_in_card = fields.Float(string='Available in Card', compute='_compute_available_in_card', store=False)
    serial_no = fields.Char(string='Serial No')
    product_code = fields.Char(string='Product Code', related='product_id.default_code', readonly=True)
    quantity_lost = fields.Float(string='Quantity Lost', default=1.0,required=True)
    price_unit = fields.Float(related='product_id.lst_price', string="Price", readonly=True)
    total_price = fields.Float(string='Total Price', compute='_compute_total_price', store=True)
    quantity_lost = fields.Float(string='Quantity', default=1, required=True)
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measure', required=True)

    @api.depends('quantity_lost', 'price_unit')
    def _compute_total_price(self):
        for rec in self:
            rec.total_price = rec.quantity_lost * rec.price_unit

    @api.depends('product_id', 'lost_item_id')
    def _compute_available_in_card(self):
        for rec in self:
            if rec.lost_item_id and rec.lost_item_id.employee_id:
                user_card = self.env['user.card'].search([('employee_id', '=', rec.lost_item_id.employee_id.id)], limit=1)
                if user_card:
                    product_line = user_card.property_ids.filtered(lambda p: p.product_id == rec.product_id)
                    rec.available_in_card = product_line[0].quantity if product_line else 0.0
                else:
                    rec.available_in_card = 0.0
            else:
                rec.available_in_card = 0.0

    @api.depends('lost_item_id.employee_id')
    def _compute_allowed_products(self):
        for record in self:
            record.allowed_product_ids = False
            if record.lost_item_id and record.lost_item_id.employee_id:
                user_card = self.env['user.card'].search([('employee_id', '=', record.lost_item_id.employee_id.id)], limit=1)
                record.allowed_product_ids = user_card.property_ids.mapped('product_id') if user_card else False

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.product_uom_id = self.product_id.uom_id
            self.price_unit = self.product_id.lst_price

    @api.constrains('product_id', 'quantity_lost')
    def _check_quantity_available(self):
        for rec in self:
            if rec.quantity_lost and rec.product_id:
                if rec.quantity_lost > rec.available_in_card:
                    raise ValidationError(
                        _("The reported quantity (%s) exceeds the available quantity in your card (%s) for product '%s'.") % (
                            rec.quantity_lost, rec.available_in_card, rec.product_id.display_name
                        ))