from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.tools import formatLang
from datetime import datetime
import pytz
import re
# //done by simon

class MaintainItemGatePass(models.Model):
    _name = 'maintain.item.gate.pass'
    _description = 'Maintain Item Gate Pass'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(string="Issue Number", default="OSPM", tracking=True)
    title = fields.Char(string="Title", default="DISPATCH NOTE", readonly=True)
    document_no = fields.Char(string="Document No", default="OSPM/PUR/OF/008")
    date = fields.Datetime(string='Date', default=fields.Datetime.now)
    address = fields.Char(string='Address.')
    tel_number = fields.Char(string='Tel No.', required=True)
    id_number = fields.Char(string='Id No.', required=True)
    source_location_id = fields.Many2one('stock.location', string='Store Location',required=True)
    state_by_store_head = fields.Selection([
        ('draft', "Draft"),
        ('pending', "Pending"),
        ('approved', 'Approved'),
        ('refused', 'Refused'),
    ], default='draft', tracking=True)
    responsible_id = fields.Many2one('res.users', string='Issued by', tracking=True, readonly=True, default=lambda self: self.env.user)
    supplied_to = fields.Char(string='Supplied to.', required=True)
    name_of_person = fields.Char(string='Name of Driver.')
     # Dropdown (1-5)
    plate_region_num = fields.Selection(
        selection=[
            ('1', '1'), ('2', '2'), ('3', '3'), 
            ('4', '4'), ('5', '5')
        ],
        string='Code',  
        default='1'
    )

    # Region Code Dropdown (AA, ORO, etc.)
    plate_region_code = fields.Selection(
        selection=[
            ('AA', 'AA'), ('ORO', 'ORO'), ('AM', 'AM'),
            ('TG', 'TG'), ('SN', 'SN'), ('DD', 'DD'),
            ('AF', 'AF'), ('SM', 'SM'), ('BG', 'BG'),
            ('HR', 'HR'), ('GA', 'GA'),('ET', 'ET')
        ],
        string='Region code',
        
        default='ORO'
    )

    # Plate Number (remaining part)
    plate_number = fields.Char(
        string='Number',
        size=6          
    )
    # Computed Full Plate (e.g., "1-AA-1234AB")
    # plate_full = fields.Char(
    #     string='Full Plate'
    # )
    trailer_number = fields.Char(string='Trailor Plate No')
    credit_sale = fields.Many2one('account.move', string='Credit Sales VAT Invoice', domain=[('move_type', '=', 'out_invoice'), ('state', '=', 'posted')], help="Select the invoice for credit sales.")
    cash_sale = fields.Many2one('account.move', string='Cash Sales VAT Invoice', domain=[('move_type', '=', 'out_invoice'), ('state', '=', 'posted')], help="Select the invoice for cash sales.")
    credit_sale_invoice_no = fields.Char(string='Credit Sales VAT Invoice No.', compute='_compute_invoice_numbers', store=True, readonly=True)
    cash_sale_invoice_no = fields.Char(string='Cash Sales VAT Invoice No.', compute='_compute_invoice_numbers', store=True, readonly=True)
    line_ids = fields.One2many('maintain.item.gate.pass.line', 'gate_pass_id', string='Gate Pass Lines')
    refusal_reason_store_head = fields.Text("Refusal Reason")
    store_head = fields.Many2one('hr.employee', string="Store Head", readonly=True, tracking=True)
    store_head_approved_date = fields.Datetime(string="Approved Date", readonly=True, tracking=True)
    refusal_reason_store_head_is_visible = fields.Boolean(string="Refusal Reason Is Visible", compute='_compute_refusal_reason_store_head_is_visible', store=False)
    is_creator = fields.Boolean(compute='_check_is_creator', store=False, tracking=True)
    is_store_head = fields.Boolean(string="Is Store Head", compute="_compute_is_store_head", store=False)
    is_store_keeper = fields.Boolean(string="Is Store Keeper", compute="_compute_is_store_keeper", store=False)
    gate_pass_date_formatted = fields.Char(string="Checked Date", compute="_compute_gate_pass_date_formatted", store=True)
    total_amount = fields.Float(string="Total Amount", compute="_compute_total_amount", store=True, readonly=True)
    vat_amount = fields.Float(string="VAT (15%)", compute="_compute_total_amount", store=True, readonly=True)
    total_with_vat = fields.Float(string="Total with VAT", compute="_compute_total_amount", store=True, readonly=True)
    picking_id = fields.Many2one('stock.picking', string="Stock Picking", readonly=True)

    @api.depends('line_ids.total_price')
    def _compute_total_amount(self):
        for record in self:
            total = sum(line.total_price for line in record.line_ids)
            record.total_amount = total
            record.vat_amount = total * 0.15
            record.total_with_vat = total + record.vat_amount

    @api.depends('date')
    def _compute_gate_pass_date_formatted(self):
        eat_tz = pytz.timezone('Africa/Nairobi')
        for record in self:
            if record.date:
                utc_dt = pytz.utc.localize(record.date) if not record.date.tzinfo else record.date
                eat_dt = utc_dt.astimezone(eat_tz)
                formatted_date = eat_dt.strftime("%B %-d, %Y %-I%p").replace("AM", "AM").replace("PM", "PM")
                record.gate_pass_date_formatted = formatted_date
            else:
                record.gate_pass_date_formatted = "N/A"
    
    
    @api.depends('credit_sale', 'cash_sale')
    def _compute_invoice_numbers(self):
        for record in self:
            record.credit_sale_invoice_no = record.credit_sale.name if record.credit_sale else False
            record.cash_sale_invoice_no = record.cash_sale.name if record.cash_sale else False

    @api.onchange('credit_sale', 'cash_sale')
    def _onchange_invoice_selection(self):
        invoice = self.credit_sale or self.cash_sale
        if invoice and not self.line_ids:
            new_lines = []
            for invoice_line in invoice.invoice_line_ids.filtered(lambda l: l.product_id):
                new_lines.append((0, 0, {
                    'item_no': invoice_line.product_id.default_code or str(invoice_line.id),
                    'product_id': invoice_line.product_id.id,
                    'description': invoice_line.name,
                    'uom_id': invoice_line.product_uom_id.id,
                    'quantity': invoice_line.quantity,
                    'unit_price': invoice_line.price_unit,
                    'total_price': invoice_line.price_subtotal,
                }))
            self.line_ids = new_lines

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('line_ids') and (vals.get('credit_sale') or vals.get('cash_sale')):
                invoice_id = vals.get('credit_sale') or vals.get('cash_sale')
                invoice = self.env['account.move'].browse(invoice_id)
                new_lines = []
                for invoice_line in invoice.invoice_line_ids.filtered(lambda l: l.product_id):
                    new_lines.append((0, 0, {
                        'item_no': invoice_line.product_id.default_code or str(invoice_line.id),
                        'product_id': invoice_line.product_id.id,
                        'description': invoice_line.name,
                        'uom_id': invoice_line.product_uom_id.id,
                        'quantity': invoice_line.quantity,
                        'unit_price': invoice_line.price_unit,
                        'total_price': invoice_line.price_subtotal,
                    }))
                vals['line_ids'] = new_lines

            if not vals.get('name'):
                last_record = self.search([], order="id desc", limit=1)
                last_number = 0
                if last_record and last_record.name.startswith('OSPM'):
                    match = re.search(r'OSPM(\d+)', last_record.name)
                    if match:
                        last_number = int(match.group(1))
                new_name = f'OSPM{str(last_number + 1).zfill(4)}'
                vals['name'] = new_name

            vals['state_by_store_head'] = 'pending'
        
        records = super(MaintainItemGatePass, self).create(vals_list)
        
        for record in records:
            director = self.env.ref("store.group_store_head").users
            title = "Gate pass requested"
            message = "A request for the gate pass has been created."
            for user in director:
                record.send_notification(message, user, title, model=self._name, res_id=record.id)
                user.notify_success(title=title, message=message)
        return records
    @api.constrains('plate_number')
    def _validate_plate_number(self):
        for rec in self:
            if rec.plate_number:
                # Check length is exactly 5
                if len(rec.plate_number) != 5:
                    raise ValidationError(_("Plate number must be exactly 5 digits (e.g., 12345)"))
                
                # Check all characters are digits
                if not rec.plate_number.isdigit():
                    raise ValidationError(_("Plate number must contain only numbers (e.g., 12345)"))
    def write(self, vals):
        if 'line_ids' in vals:
            for line_vals in vals['line_ids']:
                if isinstance(line_vals, (list, tuple)) and len(line_vals) == 3 and line_vals[0] == 1:
                    line_id = line_vals[1]
                    line = self.env['maintain.item.gate.pass.line'].browse(line_id)
                    if 'quantity' not in line_vals[2]:
                        line_vals[2]['quantity'] = line.quantity
                    if 'unit_price' not in line_vals[2]:
                        line_vals[2]['unit_price'] = line.unit_price
        return super(MaintainItemGatePass, self).write(vals)

    @api.model
    def send_notification(self, message, user, title, model, res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

    def _check_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid.id == self.env.user.id if record.create_uid else False

    def _compute_is_store_head(self):
        for record in self:
            record.is_store_head = self.env.user.has_group("store.group_store_head")

    def _compute_is_store_keeper(self):
        for record in self:
            record.is_store_keeper = self.env.user.has_group("store.group_stock_keeper")

    @api.depends('state_by_store_head', 'refusal_reason_store_head')
    def _compute_refusal_reason_store_head_is_visible(self):
        for record in self:
            record.refusal_reason_store_head_is_visible = (
                record.state_by_store_head == 'refused' and
                bool(record.refusal_reason_store_head) and
                (record.is_store_head or record.is_creator)
            )

    def action_approve_store_head(self):
        """Approve the gate pass and move products out of stock without checking availability."""
        for record in self:
            # Ensure required fields are set
            if not record.source_location_id:
                raise ValidationError(_("Source location must be set before approving the gate pass."))
            if not record.line_ids:
                raise ValidationError(_("No products are specified in the gate pass to deliver to the customer."))

            # Set approval details
            record.state_by_store_head = 'approved'
            record.store_head_approved_date = fields.Datetime.now()
            record.store_head = self.env.user.employee_id

            # Create stock picking for customer delivery
            picking_type_out = self.env['stock.picking.type'].search([
                ('code', '=', 'outgoing'),
                ('warehouse_id.company_id', '=', self.env.company.id)
            ], limit=1)
            if not picking_type_out:
                raise ValidationError(_("No outgoing picking type found for the company. Please configure a warehouse with an outgoing operation type."))

            picking_vals = {
                'picking_type_id': picking_type_out.id,
                'location_id': record.source_location_id.id,
                'location_dest_id': self.env.ref('stock.stock_location_customers').id,  # Customer location
                'origin': record.name,
                'partner_id': record.credit_sale.partner_id.id if record.credit_sale else (record.cash_sale.partner_id.id if record.cash_sale else False),
                'state': 'draft',
            }
            picking = self.env['stock.picking'].create(picking_vals)
            record.picking_id = picking.id

            # Create stock moves for each product
            for line in record.line_ids:
                if not line.product_id or not line.quantity or not line.uom_id:
                    raise ValidationError(_("Each line must have a product, quantity, and unit of measure defined."))
                if line.product_id.type != 'product':
                    raise ValidationError(_("%s is not a stockable product. Only stockable products can be delivered.") % line.product_id.name)
                move_vals = {
                    'picking_id': picking.id,
                    'product_id': line.product_id.id,
                    'name': line.description or line.product_id.name,
                    'product_uom_qty': line.quantity,
                    'product_uom': line.uom_id.id,
                    'location_id': record.source_location_id.id,
                    'location_dest_id': self.env.ref('stock.stock_location_customers').id,
                    'state': 'draft',
                }
                self.env['stock.move'].create(move_vals)

            # Confirm and assign the picking
            picking.action_confirm()
            picking.action_assign()

            # Set quantities to done implicitly, bypassing availability
            for move in picking.move_ids:
                move.quantity_done = move.product_uom_qty

            # Validate the picking and handle any wizards
            res = picking.button_validate()
            if isinstance(res, dict):
                if res.get('res_model') == 'stock.immediate.transfer':
                    immediate_wizard = self.env['stock.immediate.transfer'].browse(res['res_id'])
                    immediate_wizard.process()
                elif res.get('res_model') == 'stock.backorder.confirmation':
                    backorder_wizard = self.env['stock.backorder.confirmation'].browse(res['res_id'])
                    backorder_wizard.process()
                # else:
                #     raise ValidationError(_("Unexpected wizard returned during validation: %s") % res.get('res_model'))

            # Ensure the picking is completed
            # if picking.state != 'done':
            #     raise ValidationError(
            #         _("Stock transfer for %s did not complete. Picking (%s) is in state '%s'. Please check configuration.") % 
            #         (record.name, picking.name, picking.state)
            #     )

            # Notify store keepers and user
            store_keeper = self.env.ref("store.group_stock_keeper").users
            title = "Customer Delivery Approved"
            message = f"Gate Pass {record.name} for {record.responsible_id.name} has been approved by the Store Head. Products have been delivered to the customer and removed from stock."
            for user in store_keeper:
                record.send_notification(message, user, title, model=self._name, res_id=record.id)
                user.notify_success(title=title, message=message)
            self.env.user.notify_success("Gate Pass Approved and Products Delivered to Customer")
    def action_reject_store_head(self):
        return {
            'name': 'Reject Gate Pass Request',
            'type': 'ir.actions.act_window',
            'res_model': 'item.gate.pass.refusal.wizard',
            'view_mode': 'form',
            'view_type': 'form',
            'target': 'new',
            'context': {
                'active_model': self._name,
                'active_id': self.id,
                'is_store_head': True,
                'default_rejection_reason': self.refusal_reason_store_head,
            },
        }

    def reset_to_draft(self):
        for record in self:
            if not record.is_store_keeper:
                raise ValidationError(_("Only the store keeper can reset to draft after refusal."))
            if record.state_by_store_head != 'refused':
                raise ValidationError(_("The gate pass can only be reset to draft from the 'Refused' state."))
            record.write({'state_by_store_head': 'draft'})

    def action_submit(self):
        if self.state_by_store_head != 'draft':
            raise ValidationError(_("The gate pass can only be submitted from Draft state."))
        self.write({'state_by_store_head': 'pending'})
        users = self.env.ref("store.group_store_head").users
        title = "Gate Pass Requested"
        message = "A gate pass request has been submitted."
        for user in users:
            if user:
                self.send_notification(message, user, title, model=self._name, res_id=self.id)
                user.notify_success(title=title, message=message)
        self.env.user.notify_success("Gate pass request submitted successfully.")
    
    @api.constrains('tel_number')
    def _validate_tel_number(self):
        for record in self:
            if record.tel_number:
                # Check if all characters are digits
                if not record.tel_number.isdigit():
                    raise ValidationError(_("Telephone number must contain only digits."))
                
                # Check if starts with 0
                if not record.tel_number.startswith('0'):
                    raise ValidationError(_("Telephone number must start with 0."))
                
                # Check if has exactly 10 digits
                if len(record.tel_number) != 10:
                    raise ValidationError(_("Telephone number must contain exactly 10 digits."))

class MaintainItemGatePassLine(models.Model):
    _name = 'maintain.item.gate.pass.line'
    _description = 'Maintain Item Gate Pass Line'

    gate_pass_id = fields.Many2one('maintain.item.gate.pass', string='Gate Pass', required=True, ondelete='cascade')
    item_no = fields.Char(string='Item No.')
    description = fields.Text(string='Description')
    product_id = fields.Many2one('product.product', string='Product')
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure')
    quantity = fields.Float(string='Quantity')
    unit_price = fields.Float(string='Unit Price')
    total_price = fields.Float(string='Total Price', compute='_compute_total_price', store=True, readonly=True)
    parent_state_by_store_head = fields.Selection(related='gate_pass_id.state_by_store_head', string='Parent Combined State', readonly=True)

    @api.depends('quantity', 'unit_price')
    def _compute_total_price(self):
        for line in self:
            line.total_price = line.quantity * line.unit_price

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id