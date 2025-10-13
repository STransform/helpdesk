from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class StoreRequisition(models.Model):
    _name = 'store.requisition'
    _description = 'Store Requisition'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="Reference", default=lambda self: _('New'), readonly=True, copy=False, help="Reference Number of store requisition", tracking = True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, default=lambda self: self._get_employee(), readonly=True, tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', compute='_compute_department_id', store=True, tracking=True)
    manager_id = fields.Many2one(
        'hr.employee', 
        string='Manager', 
        compute="_compute_manager_id",
        store=True,
        tracking=True
    )
    checker_id = fields.Many2one(
        'hr.employee',
        string='Checker',
        compute="_compute_checker_id",
        store=True,
        tracking=True
    )
    requisition_line_ids = fields.One2many('store.requisition.line', 'requisition_id', string='Requisition Lines', required=True)
    reason = fields.Text(string='Reason', tracking=True)
    employee_reject_reason = fields.Text(string='Employee Rejection Reason', readonly=True)
    dept_refusal_reason = fields.Text(string='Department Refusal Reason', readonly=True)
    store_refusal_reason = fields.Text(string='Store Refusal Reason', readonly=True)
    ceo_refusal_reason = fields.Text(string='CEO Refusal Reason', readonly=True)
    issue_voucher_id = fields.Many2one('good.issue.voucher.cost', string='Good Issue Voucher', readonly=True)
    approved_checker_id = fields.Many2one('hr.employee', string='Approved by Checker', readonly=True)
    approved_store_keeper_id = fields.Many2one('hr.employee', string='Approved by Store Keeper', readonly=True)
    checker_approved_date = fields.Datetime(string='Checker Approved Date', readonly=True)
    store_approved_date = fields.Datetime(string='Store Approved Date', readonly=True)
    received_date = fields.Datetime(string='Received Date', readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('requested', 'Requested'),
        ('dept_approved', 'Department Approved'),
        ('dept_refused','Department Refused'),
        ('checker_checked', 'Checker Checked'),
        ('ceo_approved', 'CEO Approved'),
        ('ceo_refused', 'CEO Refused'),
        ('store_approved', 'Store Approved'),
        ('store_refused', 'Store Refused'),
        ('received', 'Received'),
        ('rejected', 'Rejected')
    ], string='Status', readonly=True, copy=False, index=True, default='draft', tracking=True)
    is_manager = fields.Boolean(
        string='Is Manager',
        compute='_compute_is_manager',
        store=False
    )
    is_checker = fields.Boolean(
        string='Is Checker',
        compute='_compute_is_checker',
        store=False
    )
    is_creator = fields.Boolean(string="Is Creator", compute="_compute_is_creator", store=False)
    needs_ceo_approval = fields.Boolean(
        string='Needs CEO Approval',
        compute='_compute_needs_ceo_approval',
        store=True
    )
    # active = fields.Boolean(string='Active', default=True, copy=False)


    @api.depends('employee_id')
    def _compute_manager_id(self):
        for rec in self:
            rec.manager_id = rec.employee_id.parent_id if hasattr(rec.employee_id, 'parent_id') else False

    @api.depends('department_id')
    def _compute_checker_id(self):
        for rec in self:
            # Get checker from the checker group
            checker_group = self.env.ref('store.group_checker', raise_if_not_found=False)
            if checker_group:
                checker_users = checker_group.users.filtered(lambda u: u.employee_id)
                if checker_users:
                    # For now, assign the first available checker
                    # In a real scenario, this might be department-specific or have assignment logic
                    rec.checker_id = checker_users[0].employee_id
                else:
                    rec.checker_id = False
            else:
                rec.checker_id = False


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

    @api.depends('checker_id')
    def _compute_is_checker(self):
        for record in self:
            record.is_checker = record.checker_id.user_id.id == self.env.uid

    @api.depends('requisition_line_ids.product_id.product_tmpl_id.need_ceo_approval_for_requisition')
    def _compute_needs_ceo_approval(self):
        for record in self:
            record.needs_ceo_approval = any(
                line.product_id.product_tmpl_id.need_ceo_approval_for_requisition 
                for line in record.requisition_line_ids 
                if line.product_id
            )

    @api.depends('employee_id')
    def _compute_department_id(self):
        for record in self:
            record.department_id = record.employee_id.department_id if record.employee_id else False

  

    # @api.model
    # def create(self, vals):
    #     if vals.get('name', 'New') == 'New':
    #         vals['name'] = self.env['ir.sequence'].next_by_code('store.requisition') or 'New'
    #     return super(StoreRequisition, self).create(vals)

    # @api.model_create_multi
    # def create(self, vals):
    #     """Automatically generate a reference number for new store requisition."""
    #     if vals.get('name', _('New')) == _('New'):
    #         vals['name'] = self.env['ir.sequence'].next_by_code('store.requisition')
    #     return super(LibraryBook, self).create(vals)

    @api.model_create_multi
    def create(self, vals_list):
        """Automatically generate a reference number for new store requisition."""
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('store.requisition') or _('New')
        return super(StoreRequisition, self).create(vals_list)


    @api.model
    def send_notification(self, message, user, title, model,res_id):
        if user:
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
            self.send_notification(message, service_manager, title, model=self._name, res_id=record.id)
        self.env.user.notify_success(
            title=_("Request Sent"),
            message=_("The requisition has been submitted successfully."),
        )

    def action_dept_approve(self):
        for record in self:
            if record.needs_ceo_approval:
                # If CEO approval is needed, notify CEO instead of checker
                ceo_group = self.env.ref('user_group.group_ceo', raise_if_not_found=False)
                if ceo_group:
                    title = "Store Request Approved by Department - Awaiting CEO Approval"
                    message = f"Store Request for {record.employee_id.name} has been approved by department and requires CEO approval."
                    for user in ceo_group.users:
                        self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                record.state = 'dept_approved'
            else:
                # Normal flow: notify checker
                checker_group = self.env.ref('store.group_checker', raise_if_not_found=False)
                if checker_group:
                    title = "Store Request Approved by Department - Awaiting Checker Comments"
                    message = f"Store Request for {record.employee_id.name} has been approved by department and is awaiting your comments."
                    for user in checker_group.users:
                        self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                record.state = 'dept_approved'
        self.env.user.notify_success(
            title=_("Request Approved"),
            message=_("The requisition has been approved by the department."),
        )

    def action_dept_refuse_wizard(self):
        return {
            'name': 'Department Refusal',
            'type': 'ir.actions.act_window',
            'res_model': 'store.requisition.dept.refuse.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_requisition_id': self.id}
        }

    def action_checker_wizard(self):
        # Only allow checker action if CEO approval is not needed
        if self.needs_ceo_approval:
            raise UserError(_("This requisition requires CEO approval and cannot be processed by checker."))
        
        for record in self:
            record.state = 'checker_checked'
            record.approved_checker_id = self.env.user.employee_id
            record.checker_approved_date = fields.Datetime.now()
            
            store_keeper = self.env.ref("store.group_stock_keeper").users
            title = "Store Request Checked by Checker"
            message = f"Store Request for {record.employee_id.name} has been checked by checker."
            for user in store_keeper:
                self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
        
        self.env.user.notify_success(
            title=_("Request Checked"),
            message=_("The requisition has been checked and forwarded to store keeper."),
        )

    def action_ceo_approve_wizard(self):
        return {
            'name': 'CEO Approval',
            'type': 'ir.actions.act_window',
            'res_model': 'store.requisition.ceo.approve.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_requisition_id': self.id}
        }

    def action_ceo_refuse_wizard(self):
        return {
            'name': 'CEO Refusal',
            'type': 'ir.actions.act_window',
            'res_model': 'store.requisition.ceo.refuse.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_requisition_id': self.id}
        }

    def action_store_approve(self):
        for record in self:
            # Check if serials are properly selected for products that require serial tracking
            for line in record.requisition_line_ids:
                # Only require serial numbers for products tracked by serial numbers
                if line.product_id.tracking == 'serial':
                    if not line.serial_line_ids:
                        raise UserError(_(
                            "Serial numbers must be entered for product '%s' before approval. "
                            "Please select serial numbers for this product."
                        ) % (line.product_id.display_name))
                    
                    if len(line.serial_line_ids) != int(line.product_qty):
                        raise UserError(_(
                            "Please ensure all serial numbers are selected for product '%s'. "
                            "Required: %s, Selected: %s"
                        ) % (line.product_id.display_name, line.product_qty, len(line.serial_line_ids)))
            
            record.state = 'store_approved'
            record.approved_store_keeper_id = self.env.user.employee_id
            record.store_approved_date = fields.Datetime.now()
            
            # Set approved_checker_id based on the path taken
            if record.needs_ceo_approval:
                # For CEO approval path, there is no checker, so we can set it to a default or leave it
                record.approved_checker_id = False
            else:
                # For normal path, checker should have been set
                if not record.approved_checker_id:
                    # Try to set it from the checker group if not already set
                    checker_group = self.env.ref('store.group_checker', raise_if_not_found=False)
                    if checker_group and checker_group.users:
                        record.approved_checker_id = checker_group.users[0].employee_id
            
            title = "Store Request Approved by Store Keeper"
            message = f"Store Request for {record.employee_id.name} has been approved."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=record.id)
        self.env.user.notify_success(
            title=_("Store Approved"),
            message=_("The requisition has been approved by the store."),
        )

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
            record.received_date = fields.Datetime.now()
            title = "Store Request Received by Employee"
            message = f"You have received the store request."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=record.id)
            
            # create good.issue.voucher.cost
            
            issue_voucher = self.env['good.issue.voucher.cost'].create({
                'name': record.name,
                'employee_id': record.employee_id.id,
                'department_id': record.department_id.id,
                'manager_id': record.manager_id.id,
                'checker_id': record.approved_checker_id.id if record.approved_checker_id else False,
                'store_keeper_id': record.approved_store_keeper_id.id if record.approved_store_keeper_id else False,
                'checker_approved_date': record.checker_approved_date,
                'store_approved_date': record.store_approved_date,
                'received_date': record.received_date,
                'reason': record.reason,
                'requisition_id': record.id
            })
            
            # Store the issue voucher reference on the requisition
            record.issue_voucher_id = issue_voucher.id
            
            # create issue voucher lines
            for line in record.requisition_line_ids:
                # include serial numbers in remark
                serials = ', '.join(line.serial_line_ids.mapped('lot_id.name')) if line.serial_line_ids else ''
                self.env['good.issue.voucher.cost.line'].create({
                    'voucher_id': issue_voucher.id,
                    'product_id': line.product_id.id,
                    'product_qty': line.product_qty,
                    'product_uom_id': line.product_uom_id.id,
                    'unit_cost': line.product_id.standard_price,
                    'serial_no': serials,
                })

            # # Create and validate stock moves to decrease product quantity
            # picking_type = self.env.ref('stock.picking_type_out')
            # source_location = picking_type.default_location_src_id
            # dest_location = self.env.ref('stock.stock_location_customers')

            # picking = self.env['stock.picking'].create({
            #     'picking_type_id': picking_type.id,
            #     'location_id': source_location.id,
            #     'location_dest_id': dest_location.id,
            #     'origin': record.name,
            # })

            # for line in record.requisition_line_ids:
            #     move = self.env['stock.move'].create({
            #         'name': f'Requisition: {record.name}',
            #         'product_id': line.product_id.id,
            #         'product_uom_qty': line.product_qty,
            #         'product_uom': line.product_uom_id.id,
            #         'picking_id': picking.id,
            #         'location_id': source_location.id,
            #         'location_dest_id': dest_location.id,
            #     })
                
            #     # Create move lines based on product tracking
            #     if line.product_id.tracking == 'serial':
            #         if not line.serial_line_ids:
            #             raise UserError(_(
            #                 "Serial numbers are required for serialized product '%s'."
            #             ) % line.product_id.display_name)
            #         for serial_line in line.serial_line_ids:
            #             self.env['stock.move.line'].create({
            #                 'move_id': move.id,
            #                 'product_id': line.product_id.id,
            #                 'product_uom_id': line.product_uom_id.id,
            #                 'location_id': source_location.id,
            #                 'location_dest_id': dest_location.id,
            #                 'lot_id': serial_line.lot_id.id,
            #                 'quantity': 1.0,
            #             })
            #     else:
            #         # For non-serialized products, create a single move line
            #         self.env['stock.move.line'].create({
            #             'move_id': move.id,
            #             'product_id': line.product_id.id,
            #             'product_uom_id': line.product_uom_id.id,
            #             'location_id': source_location.id,
            #             'location_dest_id': dest_location.id,
            #             'quantity': line.product_qty,
            #         })
            
            # picking.action_confirm()
            # picking.action_assign()
            
            # # For moves with serial numbers, the move lines are already created with qty_done
            # # For non-serial moves, we need to set the quantity on the move
            # for move in picking.move_ids_without_package:
            #     if not move.move_line_ids:
            #         # Only set quantity for moves without move lines (non-serialized products)
            #         move.quantity = move.product_uom_qty
            
            # picking.button_validate()

            # create or update user card for the employee after requisition is received
            user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
            if not user_card:
                user_card = self.env['user.card'].sudo().create({
                    # 'name': record.employee_id.name,  # Or a more generic name this will skip the sequence naming
                    'employee_id': record.employee_id.id,
                    'department_id': record.department_id.id,
                    'manager_id': record.manager_id.id,
                })

            for line in record.requisition_line_ids:
                if line.is_user_card_product:  # Only add if flagged for user card
                    if line.product_id.tracking == 'serial':
                        # Create one user card line per serial
                        for serial in line.serial_line_ids:
                            line_vals = {
                                'card_id': user_card.id,
                                'product_id': line.product_id.id,
                                'quantity': 1.0,
                                'uom_id': line.product_uom_id.id,
                                'lot_id': serial.lot_id.id,
                                'serial_no': serial.lot_id.name,
                                'product_code': line.product_code,
                                'unit_price': line.product_id.standard_price,
                                'total_price': line.product_id.standard_price,
                            }
                            self.env['user.card.product.line'].sudo().create(line_vals)
                    else:
                        # Non-serialized
                        line_vals = {
                            'card_id': user_card.id,
                            'product_id': line.product_id.id,
                            'quantity': line.product_qty,
                            'uom_id': line.product_uom_id.id,
                            'serial_no': line.serial_no,
                            'product_code': line.product_code,
                            'unit_price': line.product_id.standard_price,
                            'total_price': line.product_qty * line.product_id.standard_price,
                        }
                        self.env['user.card.product.line'].sudo().create(line_vals)
        self.env.user.notify_success(
            title=_("Request Received"),
            message=_("The requisition has been marked as received."),
        )
        
    def action_ceo_confirm(self):
        self.write({
            'state': 'ceo_approved'
        })
        self.env.user.notify_success(
            title=_("Request Approved"),
            message=_("Your CEO approval has been submitted."),
        )
        store_keeper = self.env.ref("store.group_stock_keeper").users
        title = "Store Request CEO Approved"
        message = f"Store Request for {self.employee_id.name} has been approved by CEO."
        for user in store_keeper:
            self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)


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
            if record.state in ['dept_refused', 'store_refused', 'ceo_refused']:
                record.state = 'draft'
                # Clear refusal reasons when setting back to draft
                record.dept_refusal_reason = False
                record.store_refusal_reason = False
                record.ceo_refusal_reason = False
        self.env.user.notify_info(
            title=_("Draft Restored"),
            message=_("The requisition has been reset to draft."),
        )
        
    def action_select_serials_wizard(self):
        return {
            'name': 'Select Serial Numbers',
            'type': 'ir.actions.act_window',
            'res_model': 'store.requisition.serial.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_requisition_id': self.id}
        }
        
    def action_view_issue_voucher(self):
        self.ensure_one()
        return {
            'name': 'Good Issue Voucher',
            'type': 'ir.actions.act_window',
            'res_model': 'good.issue.voucher.cost',
            'view_mode': 'form',
            'res_id': self.issue_voucher_id.id,
            'target': 'current',
        }
        
class StoreRequisitionLine(models.Model):
    _name = 'store.requisition.line'
    _description = 'Store Requisition Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']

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
        required=True,
        tracking=True
    )

    is_user_card_product = fields.Boolean(
        string='Is User Card Product',
        related='product_id.is_user_card_product', 
        readonly=False
    )

    product_qty = fields.Float(
        string='Quantity',
        default=1.0,
        required=True,
        tracking=True
    )
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measurements', default=lambda self: self.env.ref('uom.product_uom_unit').id)
    available = fields.Float(string='In Stock Quantity', compute='_compute_available', store=False)
    serial_line_ids = fields.One2many(
        'store.requisition.line.serial',
        'line_id',
        string='Serial Lines'
    )
   
    serial_no = fields.Char(
        string='Serial No',
        compute='_compute_serial_info',
        store=True,
        tracking=True
    )
    specification = fields.Char(
        string='Specification',
        compute='_compute_serial_info',
        store=True
    )
    
    product_code = fields.Char(string='Product Code',related='product_id.default_code', readonly=True)
    unit_price = fields.Float(related='product_id.lst_price', string="Unit Price", readonly=True)
    parent_state = fields.Selection(related='requisition_id.state', string='Requisition State', store=False, readonly=True)    
    remark = fields.Text(string='Remarks', tracking=True)
    total_price = fields.Float(string='Total Price', compute='_compute_total_price', store=True)

    show_available_stock_on_requisition = fields.Boolean(
        string='Show Available Stock (Setting)',
        compute='_compute_show_available_stock_on_requisition',
        compute_sudo=True,
        store=False,
        help="Reflects the global setting to show 'In Stock Quantity' on requisition lines."
    )

    @api.depends('unit_price', 'product_qty')
    def _compute_total_price(self):
        for rec in self:
            rec.total_price = rec.unit_price * rec.product_qty

    @api.depends('product_id')
    def _compute_available(self):
        for rec in self:
            rec.available = rec.product_id.qty_available if rec.product_id else 0.0

    @api.depends()
    def _compute_show_available_stock_on_requisition(self):
        # Read system parameter, default to 'False' if not set
        value = self.env['ir.config_parameter'].sudo().get_param('store.show_available_stock_on_requisition')
        
        for rec in self:
            rec.show_available_stock_on_requisition = value

    @api.depends()
    def _compute_is_stock_keeper(self):
        for rec in self:
            rec.is_stock_keeper = self.env.user.has_group('store.group_stock_keeper')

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
                    'message': f"The requested quantity for an item exceeds the available ammount. Please adjust the quantity or make a purchase request."
                }
            }

    @api.depends('serial_line_ids')
    def _compute_serial_info(self):
        for rec in self:
            if rec.serial_line_ids:
                serials = rec.serial_line_ids.mapped('lot_id.name')
                rec.serial_no = ', '.join(serials) if serials else ''
                specs = rec.serial_line_ids.mapped('specification')
                rec.specification = ', '.join(filter(None, specs)) if specs else ''
            else:
                rec.serial_no = ''
                rec.specification = ''

    @api.constrains('product_qty', 'serial_line_ids')
    def _check_serial_lines_count(self):
        for rec in self:
            if rec.serial_line_ids:
                if len(rec.serial_line_ids) != int(rec.product_qty):
                    raise ValidationError(_(
                        "The number of serial lines (%s) must match the product quantity (%s)."
                    ) % (len(rec.serial_line_ids), rec.product_qty))

    def action_open_serial_wizard(self):
        return self.requisition_id.action_select_serials_wizard()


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
        self.env.user.notify_warning(
            title=_("Request Rejected"),
            message=_("You rejected the requisition."),
        )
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
        self.env.user.notify_warning(
            title=_("Request Refused"),
            message=_("You refused the requisition on behalf of the department."),
        )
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
        self.env.user.notify_warning(
            title=_("Request Refused"),
            message=_("You refused the requisition on behalf of the store."),
        )
        # Send notification to employee
        title = "Store Request Refused by Store Keeper"
        message = f"Your stock Request has been refused by store keeper. Reason: {self.refusal_reason}"
        self.requisition_id.send_notification(message, self.requisition_id.employee_id.user_id, title, model=self.requisition_id._name, res_id=self.requisition_id.id)


class StoreRequisitionCEOApproveWizard(models.TransientModel):
    _name = 'store.requisition.ceo.approve.wizard'
    _description = 'Store Requisition CEO Approve Wizard'

    requisition_id = fields.Many2one('store.requisition', string='Requisition', required=True)

    def action_confirm(self):
        self.requisition_id.write({
            'state': 'ceo_approved'
        })
        self.env.user.notify_success(
            title=_("Request Approved"),
            message=_("Your CEO approval has been submitted."),
        )
        store_keeper = self.env.ref("store.group_stock_keeper").users
        title = "Store Request CEO Approved"
        message = f"Store Request for {self.requisition_id.employee_id.name} has been approved by CEO."
        for user in store_keeper:
            self.requisition_id.send_notification(message=message, user=user, title=title, model=self.requisition_id._name, res_id=self.requisition_id.id)


class StoreRequisitionCEORefuseWizard(models.TransientModel):
    _name = 'store.requisition.ceo.refuse.wizard'
    _description = 'Store Requisition CEO Refuse Wizard'

    refusal_reason = fields.Text(string='Refusal Reason', required=True)
    requisition_id = fields.Many2one('store.requisition', string='Requisition', required=True)

    def action_refuse(self):
        self.requisition_id.write({
            'state': 'ceo_refused',
            'ceo_refusal_reason': self.refusal_reason
        })
        self.env.user.notify_warning(
            title=_("Request Refused"),
            message=_("You refused the requisition on behalf of the CEO."),
        )
        # Send notification to employee
        title = "Store Request Refused by CEO"
        message = f"Your stock Request has been refused by CEO. Reason: {self.refusal_reason}"
        self.requisition_id.send_notification(message, self.requisition_id.employee_id.user_id, title, model=self.requisition_id._name, res_id=self.requisition_id.id)


class StoreRequisitionLineSerial(models.Model):
    _name = 'store.requisition.line.serial'
    _description = 'Store Requisition Line Serial'

    line_id = fields.Many2one(
        'store.requisition.line',
        string='Requisition Line',
        required=True,
        ondelete='cascade'
    )
    lot_id = fields.Many2one(
        'stock.lot',
        string='Serial/Lot Number',
        required=True,
        domain="[('product_id', '=', parent.product_id)]"
    )
    specification = fields.Char(string='Specification')

    @api.onchange('lot_id')
    def _onchange_lot_id(self):
        if self.lot_id:
            # Set specification from lot's product description if available
            self.specification = self.lot_id.product_id.description or ''


class StoreRequisitionSerialSelection(models.TransientModel):
    _name = 'store.requisition.serial.selection'
    _description = 'Store Requisition Serial Selection'

    wizard_id = fields.Many2one('store.requisition.serial.wizard', required=True)
    line_id = fields.Many2one('store.requisition.line', string='Requisition Line', required=True)
    lot_id = fields.Many2one('stock.lot', string='Serial/Lot', domain="[('product_id', '=', product_id), ('id', 'in', available_lot_ids)]")
    specification = fields.Char(string='Specification')
    product_id = fields.Many2one('product.product', related='line_id.product_id', readonly=True, compute_sudo=True)
    product_qty = fields.Float(related='line_id.product_qty', readonly=True, compute_sudo=True)
    available_lot_ids = fields.Many2many('stock.lot', string='Available Lots', compute='_compute_available_lot_ids', store=False)

    @api.onchange('lot_id')
    def _onchange_lot_id(self):
        if self.lot_id:
            # Set specification from lot's product description if available
            self.specification = self.lot_id.product_id.description or ''

    @api.depends('product_id')
    def _compute_available_lot_ids(self):
        for rec in self:
            if rec.product_id:
                # Find available lots for this product with positive available quantity
                # Only include internal stock locations where the product is actually located
                quants = self.env['stock.quant'].search([
                    ('product_id', '=', rec.product_id.id),
                    ('location_id.usage', '=', 'internal'), 
                    ('quantity', '>', 0),
                    ('lot_id', '!=', False)
                ])
                
                # Filter to only available quants (quantity > reserved_quantity)
                available_quants = quants.filtered(lambda q: q.quantity - q.reserved_quantity > 0)
                
                # Further filter out lots that are already assigned to confirmed/assigned pickings
                # that are not yet done or cancelled
                assigned_lot_ids = set()
                pending_moves = self.env['stock.move.line'].search([
                    ('product_id', '=', rec.product_id.id),
                    ('location_id.usage', '=', 'internal'), 
                    ('lot_id', '!=', False),
                    ('state', 'not in', ['done', 'cancel']),
                    ('move_id.state', 'not in', ['done', 'cancel'])
                ])
                assigned_lot_ids = set(pending_moves.mapped('lot_id.id'))
                
                # Filter available quants to exclude those with lots already in pending moves
                final_available_quants = available_quants.filtered(
                    lambda q: q.lot_id.id not in assigned_lot_ids
                )
                
                rec.available_lot_ids = final_available_quants.mapped('lot_id')
            else:
                rec.available_lot_ids = self.env['stock.lot']


class StoreRequisitionSerialWizard(models.TransientModel):
    _name = 'store.requisition.serial.wizard'
    _description = 'Store Requisition Serial Selection Wizard'

    requisition_id = fields.Many2one('store.requisition', string='Requisition', required=True)
    serial_selection_ids = fields.One2many(
        'store.requisition.serial.selection',
        'wizard_id',
        string='Available Serials'
    )

    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)
        req_id = self._context.get('default_requisition_id')
        if req_id:
            req = self.env['store.requisition'].sudo().browse(req_id)
            selections = []
            
            # Check if we're in edit mode (requisition already approved with serials)
            if req.state == 'store_approved' and req.requisition_line_ids:
                # Edit mode: pre-populate with existing serial selections
                for line in req.requisition_line_ids:
                    if line.serial_line_ids:
                        for serial_line in line.serial_line_ids:
                            selections.append({
                                'line_id': line.id,
                                'lot_id': serial_line.lot_id.id,
                                'specification': serial_line.specification or '',
                            })
                    else:
                        # Handle case where line has no serials but should have them
                        for _ in range(int(line.product_qty)):
                            selections.append({
                                'line_id': line.id,
                                'lot_id': False,
                                'specification': '',
                            })
            else:
                # Initial selection mode
                picking_type = self.env.ref('stock.picking_type_out').sudo()
                source_location = picking_type.default_location_src_id
                
                for line in req.requisition_line_ids:
                    # Find available lots for this product with positive available quantity
                    # and not already assigned to pending stock moves
                    # Only include internal stock locations where the product is actually located
                    quants = self.env['stock.quant'].sudo().search([
                        ('product_id', '=', line.product_id.id),
                        ('location_id.usage', '=', 'internal'), 
                        ('quantity', '>', 0),
                        ('lot_id', '!=', False)
                    ])
                    
                    # Filter to only available quants (quantity > reserved_quantity)
                    available_quants = quants.filtered(lambda q: q.quantity - q.reserved_quantity > 0)
                    
                    # Further filter out lots that are already assigned to confirmed/assigned pickings
                    # that are not yet done or cancelled
                    assigned_lot_ids = set()
                    pending_moves = self.env['stock.move.line'].sudo().search([
                        ('product_id', '=', line.product_id.id),
                        ('location_id.usage', '=', 'internal'), 
                        ('lot_id', '!=', False),
                        ('state', 'not in', ['done', 'cancel']),
                        ('move_id.state', 'not in', ['done', 'cancel'])
                    ])
                    assigned_lot_ids = set(pending_moves.mapped('lot_id.id'))
                    
                    # Filter available quants to exclude those with lots already in pending moves
                    final_available_quants = available_quants.filtered(
                        lambda q: q.lot_id.id not in assigned_lot_ids
                    )
                    
                    available_lot_ids = final_available_quants.mapped('lot_id.id')
                    available_lots = self.env['stock.lot'].sudo().browse(available_lot_ids)
                    
                    # Only add selections if there are available serials
                    if available_lots:
                        for _ in range(int(line.product_qty)):
                            selections.append({
                                'line_id': line.id,
                                'lot_id': False,
                                'specification': '',
                            })
            res['serial_selection_ids'] = [(0, 0, selection) for selection in selections]
        return res

    def action_confirm(self):
        # Check for empty serial selections
        empty_selections = self.serial_selection_ids.sudo().filtered(lambda s: not s.lot_id)
        if empty_selections:
            empty_products = [name for name in empty_selections.mapped('line_id.product_id.display_name') if name]
            raise UserError(_(
                "Please assign serial numbers to all products before confirming:\n%s\n\n"
                "All products require a serial number to be selected."
            ) % '\n'.join(set(empty_products)))
        
        # Check for duplicate serial numbers across different products
        lot_usage = {}
        for selection in self.serial_selection_ids.sudo():
            if selection.lot_id:
                lot_id = selection.lot_id.id
                line = selection.line_id.sudo()
                if not line:
                    continue
                product_name = line.product_id.display_name or _('Unknown Product')
                lot_usage.setdefault(lot_id, []).append(product_name)

        # Check for duplicates
        duplicate_lots = []
        for lot_id, products in lot_usage.items():
            if len(products) > 1:
                lot_record = self.env['stock.lot'].sudo().browse(lot_id)
                lot_name = lot_record.name or _('Unknown Serial')
                duplicate_lots.append(f"Serial '{lot_name}' is used for products: {', '.join(products)}")
        
        if duplicate_lots:
            raise UserError(_(
                "Duplicate serial numbers detected:\n%s\n\n"
                "Each serial number can only be assigned to one product."
            ) % '\n'.join(duplicate_lots))
        
        # Collect information before clearing
        line_info = {}
        for selection in self.serial_selection_ids.sudo():
            if selection.lot_id:
                line = selection.line_id.sudo()
                if not line:
                    continue
                line_id = line.id
                if line_id not in line_info:
                    line_info[line_id] = {
                        'product_id': line.product_id.id,
                        'product_uom_id': line.product_uom_id.id,
                        'is_user_card_product': line.is_user_card_product,
                        'remark': line.remark,
                        'serials': []
                    }
                line_info[line_id]['serials'].append({
                    'lot_id': selection.lot_id.id,
                    'specification': selection.specification
                })
        
        # Clear existing requisition lines
        requisition = self.requisition_id.sudo()
        requisition.requisition_line_ids.unlink()
        
        # Create new requisition lines
        for line_id, info in line_info.items():
            for serial in info['serials']:
                new_line = self.env['store.requisition.line'].sudo().create({
                    'requisition_id': requisition.id,
                    'product_id': info['product_id'],
                    'product_qty': 1,
                    'product_uom_id': info['product_uom_id'],
                    'is_user_card_product': info['is_user_card_product'],
                    'remark': info['remark'],
                })
                # Create serial line
                self.env['store.requisition.line.serial'].sudo().create({
                    'line_id': new_line.id,
                    'lot_id': serial['lot_id'],
                    'specification': serial['specification']
                })
        self.env.user.notify_success(
            title=_("Serial Numbers Saved"),
            message=_("Serial selections have been applied to the requisition."),
        )
        return {'type': 'ir.actions.act_window_close'}
