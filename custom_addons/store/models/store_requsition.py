from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class StoreRequisition(models.Model):
    _name = 'store.requisition'
    _description = 'Store Requisition'

    name = fields.Char(string="Requisition Reference", default="New", readonly=True, copy=False)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, default=lambda self: self._get_employee(), readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', compute='_compute_department_id', store=True)
    manager_id = fields.Many2one(
        'hr.employee', 
        string='Manager', 
        compute="_compute_manager_id",
        store=True
    )
    requisition_line_ids = fields.One2many('store.requisition.line', 'requisition_id', string='Requisition Lines', required=True)
    reason = fields.Text(string='Reason')
    employee_reject_reason = fields.Text(string='Employee Rejection Reason', readonly=True)
    dept_refusal_reason = fields.Text(string='Department Refusal Reason', readonly=True)
    store_refusal_reason = fields.Text(string='Store Refusal Reason', readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('requested', 'Requested'),
        ('dept_approved', 'Department Approved'),
        ('dept_refused', 'Department Refused'),
        ('store_approved', 'Store Approved'),
        ('store_refused', 'Store Refused'),
        ('received', 'Received'),
        ('rejected', 'Rejected')
    ], string='Status', readonly=True, copy=False, index=True, default='draft')
    is_manager = fields.Boolean(
        string='Is Manager',
        compute='_compute_is_manager',
        store=False
    )
    is_creator = fields.Boolean(string="Is Creator", compute="_compute_is_creator", store=False)
    active = fields.Boolean(string='Active', default=True, copy=False)


    @api.depends('employee_id')
    def _compute_manager_id(self):
        for rec in self:
            rec.manager_id = rec.employee_id.parent_id if hasattr(rec.employee_id, 'parent_id') else False


    # there must be atleast requisition_line_ids
    @api.constrains('requisition_line_ids')
    def _check_requisition_line_ids(self):
        for rec in self:
            if not rec.requisition_line_ids:
                raise ValidationError("There must be atleast one requisition line")
            if rec.requisition_line_ids.filtered(lambda x: x.product_qty <= 0):
                raise ValidationError("Quantity must be greater than zero")


    def _get_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)


    @api.depends('create_uid')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid.id == self.env.user.id

    @api.depends('manager_id')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = record.manager_id.user_id.id == self.env.uid

    @api.depends('employee_id')
    def _compute_department_id(self):
        for record in self:
            record.department_id = record.employee_id.department_id if record.employee_id else False

  

    @api.model
    def create(self, vals):
        # Assign sequence only when the record is saved

        if not vals.get('name'):
            last_record = self.search([], order="id desc", limit=1)
            last_number = 0
            if last_record and last_record.name.startswith('SR'):
                last_number = int(last_record.name[4:])  # Extract the number part
            
            new_name = 'SR' + str(last_number + 1).zfill(4)
            vals['name'] = new_name
            employee = self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
            if not employee:
                raise UserError("No employee is assigned to the current user.")
            
        return super(StoreRequisition, self).create(vals)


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
            # for notification
            service_manager = record.manager_id.user_id
            title = "Store Request arrived"
            message = f"{record.employee_id.name} Requested some products"
            self.send_notification(message, service_manager, title, model = self._name, res_id = self.id)

    def action_dept_approve(self):
        for record in self:
        
            record.state = 'dept_approved'
            store_keeper = self.env.ref("store.group_stock_keeper").users
            title = "Store Request Approved by department"
            message = f"Strore Request for {record.employee_id.name} has been approved."
            for user in store_keeper:
                self.send_notification(message = message, user = user, title = title, model = self._name, res_id = self.id) 
                # user.notify_success(title=title, message=message)

    def action_dept_refuse_wizard(self):
        return {
            'name': 'Department Refusal',
            'type': 'ir.actions.act_window',
            'res_model': 'store.requisition.dept.refuse.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_requisition_id': self.id}
        }

    def action_store_approve(self):
        for record in self:
            record.state = 'store_approved'
            title = "Store Request Approved by Store Keeper"
            message = f"Strore Request for {record.employee_id.name} has been approved."
            self.send_notification(message, record.employee_id.user_id, title, model = self._name, res_id = self.id)

    def action_store_refuse_wizard(self):
        return {
            'name': 'Store Refusal',
            'type': 'ir.actions.act_window',
            'res_model': 'store.requisition.store.refuse.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_requisition_id': self.id}
        }

    def action_received(self):
        for record in self:
            record.state = 'received'
            title = "Store Request Received by Employee"
            message = f"You have received the store request."
            self.send_notification(message, record.employee_id.user_id, title, model = self._name, res_id = self.id)
            
            # create good.issue.voucher.cost
            
            issue_voucher = self.env['good.issue.voucher.cost'].create({
                'name': record.name,
                'employee_id': record.employee_id.id,
                'department_id': record.department_id.id,
                'manager_id': record.manager_id.id,
                'reason': record.reason,
                'requisition_id': record.id
            })
            
            # create issue voucher lines
            for line in record.requisition_line_ids:
                self.env['good.issue.voucher.cost.line'].create({
                    'voucher_id': issue_voucher.id,
                    'product_id': line.product_id.id,
                    'product_qty': line.product_qty,
                    'product_uom_id': line.product_uom_id.id,
                    'unit_cost': line.product_id.standard_price
                })

            # Create and validate stock moves to decrease product quantity
            picking_type = self.env.ref('stock.picking_type_out')
            source_location = picking_type.default_location_src_id
            dest_location = self.env.ref('stock.stock_location_customers')

            picking = self.env['stock.picking'].create({
                'picking_type_id': picking_type.id,
                'location_id': source_location.id,
                'location_dest_id': dest_location.id,
                'origin': record.name,
            })

            for line in record.requisition_line_ids:
                self.env['stock.move'].create({
                    'name': f'Requisition: {record.name}',
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.product_qty,
                    'product_uom': line.product_uom_id.id,
                    'picking_id': picking.id,
                    'location_id': source_location.id,
                    'location_dest_id': dest_location.id,
                })
            
            picking.action_confirm()
            picking.action_assign()
            for move in picking.move_ids_without_package:
                move.quantity = move.product_uom_qty
            picking.button_validate()
            
            # Create or update user card only if there are products in the 'IT Equipment' category
            if any(line.product_id.categ_id and line.product_id.categ_id.name == 'IT Equipment' for line in record.requisition_line_ids):
                user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                if not user_card:
                    user_card = self.env['user.card'].create({
                        'name': record.employee_id.name,  # Or a more generic name
                        'employee_id': record.employee_id.id,
                        'department_id': record.department_id.id,
                        'manager_id': record.manager_id.id,
                    })
                for line in record.requisition_line_ids:
                    # Only add products in the 'IT Equipment' category to the user card
                    if line.product_id.categ_id and line.product_id.categ_id.name == 'IT Equipment':
                        self.env['user.card.product.line'].create({
                            'card_id': user_card.id,
                            'product_id': line.product_id.id,
                            'quantity': line.product_qty,
                            'uom_id': line.product_uom_id.id,
                            'serial_no': line.serial_no,
                            'specification': line.specification,
                            'product_code': line.product_code,
                            'price_unit': line.product_id.standard_price,
                        })
           
    def action_reject_wizard(self):
        return {
            'name': 'Reject Requisition',
            'type': 'ir.actions.act_window',
            'res_model': 'store.requisition.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_requisition_id': self.id}
        }
    
    def action_set_to_draft(self):
        for record in self:
            if record.state in ['dept_refused', 'store_refused']:
                record.state = 'draft'
                # Clear refusal reasons when setting back to draft
                if record.state == 'dept_refused':
                    record.dept_refusal_reason = False
                elif record.state == 'store_refused':
                    record.store_refusal_reason = False
                

class StoreRequisitionLine(models.Model):
    _name = 'store.requisition.line'
    _description = 'Store Requisition Line'

    requisition_id = fields.Many2one(
        'store.requisition',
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
    product_qty = fields.Float(
        string='Quantity',
        default=1.0,
        required=True
    )
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measurements', default=lambda self: self.env.ref('uom.product_uom_unit').id)
    available = fields.Float(string='On Hand Quantity', compute='_compute_available', store=False)
    serial_no = fields.Char(string='Serial No')
    specification = fields.Char(string='Specification')
    product_code = fields.Char(string='Product Code')
    price_unit = fields.Float(related='product_id.lst_price', string="Price", readonly=True)


    @api.depends('product_id')
    def _compute_available(self):
        for rec in self:
            rec.available = rec.product_id.qty_available if rec.product_id else 0.0

    @api.constrains('product_id', 'product_qty')
    def _check_qty_available(self):
        for rec in self:
            if not rec.product_id or not rec.product_qty:
                continue  # Skip if product or qty isn't set

            # Get available quantity (on hand) for the product
            available_qty = rec.product_id.qty_available

            if rec.product_qty > available_qty:
                raise ValidationError(_(
                    "The requested quantity (%s) for product '%s' exceeds the available stock (%s). Please make a purchase request instead!"
                ) % (
                    rec.product_qty,
                    rec.product_id.display_name,
                    available_qty
                ))

    @api.onchange('product_qty')
    def _onchange_product_qty(self):
        if self.product_id and self.product_qty > self.available:
            return {
                'warning': {
                    'title': 'Insufficient Stock',
                    'message': f"The requested quantity ({self.product_qty}) exceeds the available stock ({self.available}). Please adjust the quantity or make a purchase request."
                }
            }


class StoreRequisitionRejectWizard(models.TransientModel):
    _name = 'store.requisition.reject.wizard'
    _description = 'Store Requisition Reject Wizard'

    reject_reason = fields.Text(string='Rejection Reason', required=True)
    requisition_id = fields.Many2one('store.requisition', string='Requisition', required=True)

    def action_reject(self):
        self.requisition_id.write({
            'state': 'rejected',
            'employee_reject_reason': self.reject_reason
        })
        # Send notifications to manager and store keeper
        manager = self.requisition_id.manager_id.user_id
        store_keepers = self.env.ref("store.group_stock_keeper").users
        title = "Store Request Rejected by Employee"
        message = f"Store Request for {self.requisition_id.employee_id.name} has been rejected by the employee. Reason: {self.reject_reason}"
        if manager:
            self.requisition_id.send_notification(message, manager, title, model=self.requisition_id._name, res_id=self.requisition_id.id)
        for user in store_keepers:
            self.requisition_id.send_notification(message, user, title, model=self.requisition_id._name, res_id=self.requisition_id.id)


class StoreRequisitionDeptRefuseWizard(models.TransientModel):
    _name = 'store.requisition.dept.refuse.wizard'
    _description = 'Store Requisition Department Refuse Wizard'

    refusal_reason = fields.Text(string='Refusal Reason', required=True)
    requisition_id = fields.Many2one('store.requisition', string='Requisition', required=True)

    def action_refuse(self):
        self.requisition_id.write({
            'state': 'dept_refused',
            'dept_refusal_reason': self.refusal_reason
        })
        # Send notification to employee
        title = "Store Request Refused by Department"
        message = f"Your stock Request has been refused by department. Reason: {self.refusal_reason}"
        self.requisition_id.send_notification(message, self.requisition_id.employee_id.user_id, title, model=self.requisition_id._name, res_id=self.requisition_id.id)


class StoreRequisitionStoreRefuseWizard(models.TransientModel):
    _name = 'store.requisition.store.refuse.wizard'
    _description = 'Store Requisition Store Refuse Wizard'

    refusal_reason = fields.Text(string='Refusal Reason', required=True)
    requisition_id = fields.Many2one('store.requisition', string='Requisition', required=True)

    def action_refuse(self):
        self.requisition_id.write({
            'state': 'store_refused',
            'store_refusal_reason': self.refusal_reason
        })
        # Send notification to employee
        title = "Store Request Refused by Store Keeper"
        message = f"Your stock Request has been refused by store keeper. Reason: {self.refusal_reason}"
        self.requisition_id.send_notification(message, self.requisition_id.employee_id.user_id, title, model=self.requisition_id._name, res_id=self.requisition_id.id)
