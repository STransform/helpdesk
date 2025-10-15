from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class StoreReturn(models.Model):
    _name = 'store.return'
    _description = 'Store Return'
    _inherit = ['mail.thread', 'mail.activity.mixin']


    name = fields.Char(
        string="Return Reference",
        readonly=True,
        copy=False,
        tracking=True,
        default=lambda self: _('New')
    )
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, default=lambda self: self._get_employee(), readonly=True, tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', compute='_compute_department_id', store=True, tracking=True)
    manager_id = fields.Many2one(
        'hr.employee', 
        string='Manager', 
        compute="_compute_manager_id",
        store=True,
        tracking=True
    )
    return_line_ids = fields.One2many('store.return.line', 'return_id', string='Return Lines', required=True)
    reason = fields.Text(string='Reason for return', tracking=True)
    employee_reject_reason = fields.Text(string='Employee Rejection Reason', readonly=True)
    dept_refusal_reason = fields.Text(string='Department Refusal Reason', readonly=True)
    store_refusal_reason = fields.Text(string='Store Refusal Reason', readonly=True)
    inspector_id = fields.Many2one('res.users', string='Inspector User', tracking=True)
    inspector_notes = fields.Text(string='Inspector Notes', readonly=True)
    inspection_count = fields.Integer(
        compute="_compute_inspection_count",
        string="Inspection Count",
        store=False,
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('requested', 'Requested'),
        ('department_approved', 'Department Approved'),
        ('dpt_refused', 'Department Refused'),
        ('under_inspection', 'Under Inspection'),
        ('inspections_done', 'Inspections Done'),
        ('store_received', 'Store Received'),
        ('store_refused', 'Store Refused'),
        ('rejected', 'Rejected')
    ], string='Status', readonly=True, copy=False, index=True, default='draft', tracking=True)
    is_manager = fields.Boolean(
        string='Is Manager',
        compute='_compute_is_manager',
        store=False
    )
    is_creator = fields.Boolean(string="Is Creator", compute="_compute_is_creator", store=False)
    is_store_keeper = fields.Boolean(string='Is Store Keeper', compute='_compute_is_store_keeper', store=False)
    active = fields.Boolean(string='Active', default=True, copy=False)
    allowed_product_ids = fields.Many2many('product.product', string="Allowed Products", compute="_compute_allowed_products", store=False)
    allowed_lot_ids = fields.Many2many('stock.lot', string='Allowed Lots', compute='_compute_allowed_lot_ids', store=False)
    incident_id = fields.Many2one('incident', string='Related Incident', readonly=True, copy=False)
    quality_inspection_ids = fields.One2many(
        "store.quality.inspection",
        "store_return_id",
        string="Quality Inspections",
    )
    @api.depends('employee_id')
    def _compute_manager_id(self):
        for rec in self:
            rec.manager_id = rec.employee_id.parent_id if hasattr(rec.employee_id, 'parent_id') else False

    @api.constrains('return_line_ids')
    def _check_return_line_ids(self):
        for rec in self:
            if not rec.return_line_ids:
                raise ValidationError("There must be atleast one return line")
            if rec.return_line_ids.filtered(lambda x: x.quantity_returned <= 0):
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

    def _compute_is_store_keeper(self):
        has_group = self.env.user.has_group('store.group_stock_keeper')
        for record in self:
            record.is_store_keeper = has_group

    @api.depends('employee_id')
    def _compute_department_id(self):
        for record in self:
            record.department_id = record.employee_id.department_id if record.employee_id else False

    @api.depends('employee_id')
    def _compute_allowed_products(self):
        for record in self:
            employee = self.env['hr.employee'].search([('user_id', '=', record.employee_id.user_id.id)], limit=1)
            if employee:
                user_card = self.env['user.card'].search([('employee_id', '=', employee.id)], limit=1)
                if user_card:
                    record.allowed_product_ids = user_card.property_ids.mapped('product_id')
                else:
                    record.allowed_product_ids = False
            else:
                record.allowed_product_ids = False

    @api.depends('employee_id')
    def _compute_allowed_lot_ids(self):
        for record in self:
            if record.employee_id:
                user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                if user_card:
                    lot_ids = user_card.property_ids.mapped('lot_id.id')
                    record.allowed_lot_ids = [(6, 0, lot_ids)]
                else:
                    record.allowed_lot_ids = False
            else:
                record.allowed_lot_ids = False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            name = vals.get('name')
            if not name or name == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('store.return') or _('New')
        return super(StoreReturn, self).create(vals_list)

    @api.model
    def send_notification(self, message, user, title, model, res_id):
        if user:
            self.env['custom.notification'].create({
                'title': title,
                'message': message,
                'user_id': user.id,
                'action_model': model,
                'action_res_id': res_id
            })

    def write(self, vals):
        vals = dict(vals)
        inspector_changes = {}
        if 'inspector_id' in vals:
            for record in self:
                inspector_changes[record.id] = record.inspector_id
        res = super().write(vals)
        if 'inspector_id' in vals:
            for record in self:
                previous_inspector = inspector_changes.get(record.id)
                new_inspector = record.inspector_id
                if new_inspector and new_inspector != previous_inspector:
                    title = _("Store Return Inspector Assigned")
                    message = _(
                        "You have been assigned to inspect the store return %(return_name)s requested by %(employee)s.",
                        return_name=record.name,
                        employee=record.employee_id.name if record.employee_id else ''
                    )
                    record.send_notification(message, new_inspector, title, record._name, record.id)
        return res

    def _check_inspections_done(self):
        for record in self:
            if record.state != 'under_inspection':
                continue
            all_submitted = all(
                any(inspection.state == 'submitted' for inspection in line.inspection_ids)
                for line in record.return_line_ids
            )
            if all_submitted:
                record.state = 'inspections_done'

    def action_request(self):
        for record in self:
            record.state = 'requested'
            service_manager = record.manager_id.user_id
            title = "Store Return Requested"
            message = f"{record.employee_id.name} requested to return some products"
            self.send_notification(message, service_manager, title, model=self._name, res_id=self.id)
        self.env.user.notify_success(
            title=_("Return Requested"),
            message=_("The return request has been submitted successfully."),
        )

    def action_dept_approve(self):
        for record in self:
            # Department approval no longer requires inspector assignment.
            record.state = 'department_approved'
            # Notify store keepers to Inspect
            store_keeper_group = self.env.ref("store.group_stock_keeper", raise_if_not_found=False)
            if store_keeper_group:
                title = "Store Return Ready for Inspection Assignment"
                message = f"Store return for {record.employee_id.name} was approved by Department. Please assign an inspector and start inspection."
                for user in store_keeper_group.users:
                    self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
        self.env.user.notify_success(
            title=_("Return Approved"),
            message=_("The return request has been approved by the department."),
        )

    def action_dept_refuse_wizard(self):
        return {
            'name': 'Department Refusal',
            'type': 'ir.actions.act_window',
            'res_model': 'store.return.dept.refuse.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_return_id': self.id}
        }

    def action_store_approve(self):
        for record in self:
            if record.state != 'inspections_done':
                raise UserError("Cannot receive return that hasn't been approved by inspector.")
            record.state = 'store_received'
            title = "Store Return Received by Store Keeper"
            message = f"Store Return for {record.employee_id.name} has been received."
            self.send_notification(message, record.employee_id.user_id, title, model=self._name, res_id=self.id)

            # Create and validate stock moves to increase product quantity
            picking_type = self.env.ref('stock.picking_type_in')
            source_location = self.env.ref('stock.stock_location_customers')
            warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
            dest_location = warehouse.lot_stock_id

            picking = self.env['stock.picking'].create({
                'picking_type_id': picking_type.id,
                'location_id': source_location.id,
                'location_dest_id': dest_location.id,
                'origin': record.name,
            })

            for line in record.return_line_ids:
                move = self.env['stock.move'].create({
                    'name': line.product_id.name,
                    'product_id': line.product_id.id,
                    'product_uom_qty': line.quantity_returned,
                    'product_uom': line.product_uom_id.id,
                    'picking_id': picking.id,
                    'location_id': source_location.id,
                    'location_dest_id': dest_location.id,
                })
                if line.serial_no:
                    self.env['stock.move.line'].create({
                        'move_id': move.id,
                        'lot_id': line.serial_no.id,
                        'quantity': line.quantity_returned,
                        'product_id': line.product_id.id,
                        'product_uom_id': line.product_uom_id.id,
                        'location_id': source_location.id,
                        'location_dest_id': dest_location.id,
                    })

            picking.action_confirm()
            picking.action_assign()

            # Create move lines for non-serialized moves and set quantities
            for move in picking.move_ids_without_package:
                if not move.move_line_ids:
                    # Create move line for non-serialized products
                    self.env['stock.move.line'].create({
                        'move_id': move.id,
                        'product_id': move.product_id.id,
                        'quantity': move.product_uom_qty,
                        'product_uom_id': move.product_uom.id,
                        'location_id': move.location_id.id,
                        'location_dest_id': move.location_dest_id.id,
                    })

            picking.button_validate()

            # Delete items from user card
            for line in record.return_line_ids:
                if line.serial_no:
                    # Find and remove the card line with this lot
                    user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                    if user_card:
                        card_line = user_card.property_ids.filtered(lambda p: p.lot_id == line.serial_no)
                        if card_line:
                            card_line.unlink()
                else:
                    # Find user card
                    user_card = self.env['user.card'].search([('employee_id', '=', record.employee_id.id)], limit=1)
                    if user_card:
                        # Find and update the product line in user card
                        product_lines = user_card.property_ids.filtered(lambda p: p.product_id == line.product_id and not p.serial_no)
                        if product_lines:
                                    pl = product_lines[0]
                                    new_qty = pl.quantity - line.quantity_returned
                                    if new_qty <= 0:
                                        pl.unlink()
                                    else:
                                        pl.write({'quantity': new_qty})
        self.env.user.notify_success(
            title=_("Return Received"),
            message=_("The return has been received by the store."),
        )

    def action_store_refuse_wizard(self):
        return {
            'name': 'Store Refusal',
            'type': 'ir.actions.act_window',
            'res_model': 'store.return.store.refuse.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_return_id': self.id}
        }

    def action_store_inspect(self):
        """Store keeper assigns inspector and moves state to under_inspection."""
        self.ensure_one()
        if self.state != 'department_approved':
            raise UserError(_("You can only start inspection after department approval."))
        if not self.inspector_id:
            raise UserError(_("Please set an Inspector before starting inspection."))
        inspector_user = self.inspector_id
        if not inspector_user.has_group("store.group_quality_inspector"):
            raise UserError(_("The selected inspector must belong to the Quality Inspector group."))
        # if inspector_user.has_group("store.group_stock_keeper"):
        #     raise UserError(_("The selected inspector cannot be a member of the Store Keeper group."))

        inspections_to_open = self.env['store.quality.inspection']
        for line in self.return_line_ids:
            if line.inspection_ids:
                inspections_to_open |= line.inspection_ids
                continue  # Skip creating a new one

            template = self.env['store.quality.checklist.template'].search([('product_id', '=', line.product_id.id)], limit=1)
            if not template:
                raise UserError(_("No quality checklist template found for product: %s") % line.product_id.display_name)

            inspection = self.env['store.quality.inspection'].create({
                'return_line_id': line.id,
                'product_id': line.product_id.id,
                'inspector_id': self.inspector_id.id,
                'storekeeper_id': self.env.uid,
            })
            inspections_to_open |= inspection

        self.write({'state': 'under_inspection'})

        # Notify inspector
        title = "Store Return Assigned for Inspection"
        message = f"You have been assigned to inspect the return request from {self.employee_id.name}."
        self.send_notification(message, self.inspector_id, title, model=self._name, res_id=self.id)
        self.env.user.notify_success(
            title=_("Inspection Started"),
            message=_("The return has been assigned for inspection."),
        )

    @api.depends('return_line_ids.inspection_ids')
    def _compute_inspection_count(self):
        for record in self:
            record.inspection_count = sum(len(line.inspection_ids) for line in record.return_line_ids)

    def action_view_incident(self):
        """View the related incident record."""
        self.ensure_one()
        if not self.incident_id:
            return
        return {
            'type': 'ir.actions.act_window',
            'name': 'Related Incident',
            'view_mode': 'form',
            'res_model': 'incident',
            'res_id': self.incident_id.id,
            'target': 'current',
        }

    def action_open_inspection_for_user(self):
        """
        Open the quality inspection form for the current user (inspector)
        for this store return. If multiple inspections exist, prefer a
        pending one (state != 'submitted'). If none exist for the user,
        fall back to a list filtered by this return.
        """
        self.ensure_one()
        Inspection = self.env['store.quality.inspection']

        # Inspections are linked via return_line_id to this return
        domain = [('return_line_id.return_id', '=', self.id)]
        # Prefer inspections assigned to the current user
        assigned_domain = domain + [('inspector_id', '=', self.env.user.id)]
        inspections = Inspection.search(assigned_domain, order='create_date asc')
        pending = inspections.filtered(lambda i: i.state != 'submitted')

        inspection_to_open = (pending[:1] or inspections[:1])
        if inspection_to_open:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'store.quality.inspection',
                'view_mode': 'form',
                'res_id': inspection_to_open.id,
                'target': 'current',
                'context': {
                    'default_return_line_id': inspection_to_open.return_line_id.id,
                    'default_product_id': inspection_to_open.product_id.id,
                }
            }

        # Fallback: return a literal action dict to avoid access to ir.actions.act_window
        return {
            'name': _('Quality Inspections'),
            'type': 'ir.actions.act_window',
            'res_model': 'store.quality.inspection',
            'view_mode': 'list,form',
            'domain': domain,
            'target': 'current',
            'context': {
                'search_default_return_id': self.id,
            }
        }

class StoreReturnLine(models.Model):
    _name = 'store.return.line'
    _description = 'Store Return Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    return_id = fields.Many2one(
        'store.return',
        string='Return Reference',
        required=True,
        ondelete='cascade',
        index=True,
        copy=False
    )
    inspection_ids = fields.One2many(
        "store.quality.inspection",
        "return_line_id",
        string="Inspections",
    )
    product_id = fields.Many2one('product.product', string='Product', required=True, tracking=True)
    quantity_returned = fields.Float(string='Quantity Returned', default=1.0,required=True, tracking=True)
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measurements', default=lambda self: self.env.ref('uom.product_uom_unit').id)
    available_in_card = fields.Float(string='Available in Card', compute='_compute_available_in_card', store=False)
    serial_no = fields.Many2one('stock.lot', string='Serial No', tracking=True)
    product_code = fields.Char(string='Product Code', related='product_id.default_code', readonly=True)
    price_unit = fields.Float(related='product_id.lst_price', string="Price", readonly=True)
    parent_state = fields.Selection(related='return_id.state', string='Return State', store=False, readonly=True)
    is_serialized = fields.Boolean(string='Is Serialized', compute='_compute_is_serialized', store=False)


    @api.depends('product_id', 'return_id')
    def _compute_available_in_card(self):
        for rec in self:
            if rec.return_id and rec.return_id.employee_id:
                user_card = self.env['user.card'].search([('employee_id', '=', rec.return_id.employee_id.id)], limit=1)
                if user_card:
                    product_lines = user_card.property_ids.filtered(lambda p: p.product_id == rec.product_id)
                    if product_lines:
                        if rec.is_serialized:
                            rec.available_in_card = len(product_lines.filtered(lambda p: p.serial_no))
                        else:
                            rec.available_in_card = sum(product_lines.filtered(lambda p: not p.serial_no).mapped('quantity'))
                    else:
                        rec.available_in_card = 0.0
                else:
                    rec.available_in_card = 0.0
            else:
                rec.available_in_card = 0.0

    @api.depends('product_id')
    def _compute_is_serialized(self):
        for rec in self:
            rec.is_serialized = rec.product_id.tracking == 'serial' if rec.product_id else False

    def _get_serial_domain(self):
        if self.return_id and self.return_id.employee_id and self.product_id:
            # Get lots from user's card for this product
            user_card = self.env['user.card'].search([('employee_id', '=', self.return_id.employee_id.id)], limit=1)
            if user_card:
                card_lines = user_card.property_ids.filtered(lambda p: p.product_id == self.product_id and p.lot_id)
                lot_ids = card_lines.mapped('lot_id.id')
                if self.return_id.state != 'store_received':
                    # Restrict to user's card lots
                    return [('id', 'in', lot_ids)]
                else:
                    # No restriction after return
                    return []
            return [('id', '=', False)]
        return [('id', '=', False)]

    @api.onchange('product_id')
    def _onchange_product_id(self):
        domain = [('id', '=', False)]
        if self.return_id and self.return_id.employee_id and self.product_id:
            # If the product is serialized in the user's card, force qty=1 and reset serial for a fresh choice
            user_card = self.env['user.card'].search([('employee_id', '=', self.return_id.employee_id.id)], limit=1)
            if user_card:
                product_lines = user_card.property_ids.filtered(lambda p: p.product_id == self.product_id and p.serial_no)
                if product_lines:
                    self.quantity_returned = 1.0
                    self.serial_no = False  # Reset to let user choose
            # Build domain for valid serial numbers for this employee and product
            domain = self._get_serial_domain()
        # Apply domain so that only current employee's serials for the selected product appear
        return {'domain': {'serial_no': domain}}

    @api.constrains('product_id', 'quantity_returned', 'serial_no', 'is_serialized')
    def _check_quantity_available(self):
        for rec in self:
            if not rec.product_id or not rec.quantity_returned:
                continue
            if rec.is_serialized:
                if rec.quantity_returned != 1:
                    raise ValidationError("For serialized products, quantity must be 1.")
                if not rec.serial_no:
                    raise ValidationError("Please select a serial number for serialized products.")
            else:
                if rec.quantity_returned > rec.available_in_card:
                    raise ValidationError(_(
                        "The returned quantity (%s) exceeds the available quantity in your card (%s) for product '%s'."
                    ) % (
                        rec.quantity_returned,
                        rec.available_in_card,
                        rec.product_id.display_name
                    ))


class StoreReturnRejectWizard(models.TransientModel):
    _name = 'store.return.reject.wizard'
    _description = 'Store Return Reject Wizard'

    reject_reason_note = fields.Text(string='Rejection Reason', required=True)
    return_id = fields.Many2one('store.return', string='Return', required=True)

    def action_reject(self):
        self.return_id.write({
            'state': 'rejected',
            'employee_reject_reason_note': self.reject_reason_note
        })
        self.env.user.notify_warning(
            title=_("Return Rejected"),
            message=_("You rejected the return request."),
        )


class StoreReturnDeptRefuseWizard(models.TransientModel):
    _name = 'store.return.dept.refuse.wizard'
    _description = 'Store Return Department Refuse Wizard'

    refusal_reason = fields.Text(string='Refusal Reason', required=True)
    return_id = fields.Many2one('store.return', string='Return', required=True)

    def action_refuse(self):
        self.return_id.write({
            'state': 'dpt_refused',
            'dept_refusal_reason': self.refusal_reason
        })
        self.env.user.notify_warning(
            title=_("Return Refused"),
            message=_("You refused the return request on behalf of the department."),
        )


class StoreReturnStoreRefuseWizard(models.TransientModel):
    _name = 'store.return.store.refuse.wizard'
    _description = 'Store Return Store Refuse Wizard'

    incident_type = fields.Many2one('incident.type', string='Incident Type', required=True)
    refusal_reason = fields.Text(string='Refusal Reason', required=True)
    return_id = fields.Many2one('store.return', string='Return', required=True)

    def action_refuse(self):
        self.return_id.write({
            'state': 'store_refused',
            'store_refusal_reason': self.refusal_reason
        })
        
        # Create incident record for refused return
        incident_vals = {
            'employee_id': self.return_id.employee_id.id,
            'reason': f'Store Return Refused: {self.refusal_reason}',
            'type_id': self.incident_type.id, 
            'incident_line_ids': [(0, 0, {
                'product_id': line.product_id.id,
                'quantity_lost': line.quantity_returned,
                'product_uom_id': line.product_uom_id.id,
                'serial_no': line.serial_no.id if line.serial_no else False,
            }) for line in self.return_id.return_line_ids],
            'state': 'requested'
        }
        
        # Copy attachments if any
        # if self.return_id.attachment_ids:
        #     incident_vals['attachment_ids'] = [(4, att.id) for att in self.return_id.attachment_ids]
        
        incident = self.env['incident'].create(incident_vals)
        
        # Link the incident to the store return
        self.return_id.write({'incident_id': incident.id})
        
        # Notify relevant users about the created incident
        title = "Incident Created from Refused Store Return"
        message = f"An incident record has been created for the refused return {self.return_id.name}."
        self.return_id.send_notification(message, self.return_id.employee_id.user_id, title, 'incident', incident.id)
        self.env.user.notify_warning(
            title=_("Return Refused"),
            message=_("You refused the return request on behalf of the store."),
        )
