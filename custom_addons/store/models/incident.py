from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class Incident(models.Model):
    _name = 'incident'
    _description = 'Incident'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'

    @api.model
    def _valid_field_parameter(self, field, name):
        return name == 'states' or super()._valid_field_parameter(field, name)

    name = fields.Char(string="Incident Reference", default=lambda self: _('New'), readonly=True, copy=False, help="Reference number of incident")
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, default=lambda self: self._get_employee(), readonly=True, tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', compute='_compute_department_id', store=True, tracking=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', compute='_compute_manager_id', store=True, tracking=True)
    incident_line_ids = fields.One2many('incident.line', 'incident_id', string='Incident Lines', required=True)
    reason = fields.Text(string='Reason For Incident', required=True)
    type_id = fields.Many2one('incident.type', string='Incident Type', required=True, tracking=True)
    attachment_ids = fields.One2many(
        'ir.attachment', 'res_id',
        string='Attachments',
        domain=[('res_model', '=', 'incident'), ('res_field', '=', False)],
        help="Attachments for evidence or descriptions of the cause of the incident (e.g., photos, incident reports)."
    )
    dept_comments = fields.Html(string='Department Comments', states={'requested': [('readonly', False)]}, help="Comments added by the department head about the requestor or the incident.")
    dceo_decision = fields.Selection([
        ('replace', 'Replace'),
        ('payment', 'Payment'),
        ('deduct_from_salary', 'Deduct From Salary'),
        ('no_action', 'No Action'),
    ], string='Management Decision', states={'dept_approved': [('readonly', False)]}, help="Management's decision on how to handle the incident.", tracking=True)
    payment_amount = fields.Monetary(string='Payment Amount', currency_field='currency_id', help="Amount to be paid when decision is payment.", tracking=True)
    dceo_attachment_ids = fields.One2many(
        'ir.attachment', 'res_id',
        string='DCEO Attachments',
        domain=[('res_model', '=', 'incident'), ('res_field', '=', 'dceo_attachment_ids')],
        help="Supporting documents uploaded by DCEO (e.g., committee meeting notes)."
    )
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
    ], string='Status', readonly=True, copy=False, index=True, default='draft', tracking=True)
    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id, readonly=True)
    is_creator = fields.Boolean(string="Is Creator", compute="_compute_is_creator", store=False)
    is_manager = fields.Boolean(string='Is Manager', compute='_compute_is_manager', store=False)
    is_dceo = fields.Boolean(string='Is DCEO', compute='_compute_is_dceo', store=False)

    incident_handle_id = fields.Many2one('incident.handle', string='Incident Handle', compute='_compute_incident_handle_id', store=False)

    refusal_reason = fields.Text(string='Refusal Reason', readonly=True)

    requestor_id = fields.Many2one(
        'hr.employee', 
        string='Requestor', 
        default=lambda self: self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1) or False, 
        readonly=True
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Automatically generate a reference number for new incident and set default type."""
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('incident') or _('New')
            # Set default incident type if not provided
            if not vals.get('type_id'):
                default_type = self.env['incident.type'].search([('name', '=', 'Lost Item')], limit=1)
                if default_type:
                    vals['type_id'] = default_type.id
        return super(Incident, self).create(vals_list)

    def _get_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)

    @api.constrains('requestor_id')
    def _check_requestor_id(self):
        for rec in self:
            if not rec.requestor_id and not self.env.user.has_group('base.group_system'):
                raise ValidationError("You must be an employee to report an incident! Contact the system administrator.")

    @api.constrains('manager_id')
    def _check_manager_id(self):
        for rec in self:
            if not rec.manager_id:
                raise ValidationError("Manager is not set for this department. Contact the system administrator.")

    @api.constrains('incident_line_ids')
    def _check_incident_line_ids(self):
        for rec in self:
            if not rec.incident_line_ids:
                raise ValidationError("There must be at least one incident line.")
            if rec.incident_line_ids.filtered(lambda x: x.quantity_lost <= 0):
                raise ValidationError("Quantity must be greater than zero.")

    @api.constrains('attachment_ids')
    def _check_attachment_type_and_size(self):
        allowed_mimetypes = ['application/pdf', 'image/jpeg', 'image/png']
        max_size = 5 * 1024 * 1024  # 5MB
        for record in self:
            for attachment in record.attachment_ids:
                if attachment.mimetype not in allowed_mimetypes:
                    raise ValidationError("Only PDF, JPEG, and PNG files are allowed.")
                if attachment.file_size > max_size:
                    raise ValidationError("File size must not exceed 5MB.")

    @api.constrains('dceo_attachment_ids')
    def _check_dceo_attachment_type_and_size(self):
        allowed_mimetypes = ['application/pdf', 'image/jpeg', 'image/png']
        max_size = 5 * 1024 * 1024  # 5MB
        for record in self:
            for attachment in record.dceo_attachment_ids:
                if attachment.mimetype not in allowed_mimetypes:
                    raise ValidationError("Only PDF, JPEG, and PNG files are allowed for DCEO attachments.")
                if attachment.file_size > max_size:
                    raise ValidationError("DCEO attachment file size must not exceed 5MB.")

    @api.onchange('dceo_decision', 'incident_line_ids')
    def _onchange_dceo_decision(self):
        if self.dceo_decision != 'payment':
            self.payment_amount = 0.0
    
    @api.depends('employee_id', 'employee_id.department_id')
    def _compute_department_id(self):
        for record in self:
            record.department_id = record.employee_id.department_id if record.employee_id else False
    
    @api.depends('employee_id')
    def _compute_manager_id(self):
        for rec in self:
            rec.manager_id = rec.employee_id.parent_id if hasattr(rec.employee_id, 'parent_id') else False
    @api.depends('employee_id')
    def _compute_is_dceo(self):
        dceo_group = self.env.ref("user_group.group_dceo")
        for record in self:
            record.is_dceo = dceo_group and self.env.user in dceo_group.users


    @api.depends('create_uid')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid.id == self.env.user.id

    @api.depends('manager_id')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = bool(record.manager_id and record.manager_id.user_id and record.manager_id.user_id.id == self.env.uid)

    @api.depends('state')
    def _compute_incident_handle_id(self):
        for record in self:
            record.incident_handle_id = self.env['incident.handle'].search([('incident_id', '=', record.id)], limit=1)

    def unlink(self):
        for record in self:
            if record.state in ['approved', 'dept_refused', 'dceo_refused', 'refused']:
                raise ValidationError("You cannot delete an incident record that is already approved or refused.")
        return super(Incident, self).unlink()

    def send_notification(self, message, user, title, model, res_id):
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
            if record.state != 'draft':
                raise ValidationError("Only draft incident reports can be submitted.")
            record.state = 'requested'
            service_manager = record.manager_id.user_id
            title = "Incident Report Submitted"
            message = f"{record.name} reported some incident items."
            self.send_notification(message, service_manager, title, model=self._name, res_id=record.id)
            record.message_post(body=f"Incident report {record.name} submitted.", subtype_xmlid="mail.mt_comment")
        self.env.user.notify_success(
            title=_("Incident Submitted"),
            message=_("The incident has been sent to the department."),
        )

    def action_dept_approve(self):
        for record in self:
            if record.state != 'requested':
                raise ValidationError("Only requested incident reports can be approved by the department.")
            # if not self.env.user.has_group('your_module.group_department_manager'):
            #     raise ValidationError("Only department managers can approve this incident report.")
            if not record.dept_comments:
                raise ValidationError("Department comments are required before approving.")
            record.state = 'dept_approved'
            try:
                dceo_users = self.env.ref("user_group.group_dceo").users
            except ValueError:
                dceo_users = self.env['res.users']
            title = "Incident Report Approved by Department"
            message = f"Incident report for {record.name} has been approved."
            for user in dceo_users:
                self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                user.notify_success(title=title, message=message)
            record.message_post(body=f"Incident report {record.name} approved by department.", subtype_xmlid="mail.mt_comment")
        self.env.user.notify_success(
            title=_("Department Approval"),
            message=_("The incident has been approved by the department."),
        )

    def action_dept_refuse(self):
        for record in self:
            if record.state != 'requested':
                raise ValidationError("Only requested incident reports can be refused by the department.")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Refusal Reason',
            'res_model': 'incident.refusal.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id, 'active_model': self._name, 'action_type': 'dept_refuse'}
        }

    def action_dceo_approve(self):
        for record in self:
            if record.state != 'dept_approved':
                raise ValidationError("Only department-approved incident reports can be approved by DCEO.")
            if not record.dceo_decision:
                raise ValidationError("Management decision is required before approving.")
            record.state = 'dceo_approved'
            title = "Incident Report Approved by DCEO"
            message = f"Incident report for {record.name} has been approved."
            try:
                ceo_users = self.env.ref("user_group.group_ceo").users
            except ValueError:
                ceo_users = self.env['res.users']
            for user in ceo_users:
                self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                user.notify_success(title=title, message=message)
            record.message_post(body=f"Incident report {record.name} approved by DCEO.", subtype_xmlid="mail.mt_comment")
        self.env.user.notify_success(
            title=_("DCEO Approval"),
            message=_("The incident has been approved by DCEO."),
        )

    def action_dceo_refuse(self):
        for record in self:
            if record.state != 'dept_approved':
                raise ValidationError("Only department-approved incident reports can be refused by DCEO.")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Refusal Reason',
            'res_model': 'incident.refusal.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id, 'active_model': self._name, 'action_type': 'dceo_refuse'}
        }

    def action_approve(self):
        for record in self:
            if record.state != 'dceo_approved':
                raise ValidationError("Only DCEO-approved incident reports can be fully approved.")
            record.state = 'approved'
            employee = record.employee_id.user_id
            title = "Incident Report Approved"
            message = f"Incident report for {record.name} has been approved."
            self.send_notification(message, employee, title, model=self._name, res_id=record.id)
            try:
                store_keepers = self.env.ref("store.group_stock_keeper").users
                for user in store_keepers:
                    self.send_notification(message=message, user=user, title=title, model=self._name, res_id=record.id)
                    user.notify_success(title=title, message=message)
            except ValueError:
                pass

            # Create a new IncidentHandle record
            incident_handle = self.env['incident.handle'].create({
                'name': "H-" + record.name,
                'incident_id': record.id,
                'employee_id': record.employee_id.id,
                'department_id': record.department_id.id,
                'manager_id': record.manager_id.id,
                'reason': 'Auto-generated due to final approval',
                'handling_method': record.dceo_decision,
                'total_amount': record.payment_amount if record.dceo_decision == 'payment' else 0.0,
                'state': 'processing',
                # 'requestor_id': record.requestor_id.id,
            })

            # Log the change in chatter
            incident_handle.message_post(
                body=f"Incident record created for {record.name} by {self.env.user.name}",
                subtype_xmlid="mail.mt_comment"
            )

            # Create related IncidentLineHandle records
            for line in record.incident_line_ids:
                # Ensure quantity is 1 for serialized products
                quantity = 1.0 if line.is_serialized else line.quantity_lost
                self.env['incident.line.handle'].create({
                    'incident_handle_id': incident_handle.id,
                    'product_id': line.product_id.id,
                    'quantity_lost': quantity,
                    'product_uom_id': line.product_uom_id.id,
                    'price_unit': line.price_unit,
                    'total_price': line.total_price,
                    'serial_no': line.serial_no.id if line.serial_no else False,
                })

            incident_handle.message_post(body="Incident details added.", subtype_xmlid="mail.mt_comment")
            record.message_post(body=f"Incident report {record.name} fully approved.", subtype_xmlid="mail.mt_comment")
        self.env.user.notify_success(
            title=_("Incident Approved"),
            message=_("The incident has been fully approved."),
        )

    def action_refuse(self):
        for record in self:
            if record.state not in ['dceo_approved', 'dept_approved', 'requested']:
                raise ValidationError("Only requested, department-approved, or DCEO-approved incident reports can be refused.")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Refusal Reason',
            'res_model': 'incident.refusal.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id, 'active_model': self._name, 'action_type': 'refuse'}
        }

    def action_view_incident_handle(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Incident Handle',
            'view_mode': 'form',
            'res_model': 'incident.handle',
            'res_id': self.incident_handle_id.id,
            'target': 'current',
        }

    def write(self, vals):
        for record in self:
            if record.state in ['approved', 'dept_refused', 'dceo_refused', 'refused']:
                raise ValidationError("You cannot edit an incident record that is already approved or refused.")
        return super(Incident, self).write(vals)



class IncidentRefusalWizard(models.TransientModel):
    _name = 'incident.refusal.wizard'
    _description = 'Incident Refusal/Cancellation Wizard'

    reason = fields.Text(string='Reason', required=True)

    def action_confirm(self):
        active_id = self.env.context.get('active_id')
        active_model = self.env.context.get('active_model')
        action_type = self.env.context.get('action_type')
        record = self.env[active_model].browse(active_id)
        if active_model == 'incident':
            if action_type == 'dept_refuse':
                record.dept_comments = self.reason
                record.refusal_reason = self.reason
                record.state = 'dept_refused'
                employee = record.employee_id.user_id
                title = "Incident Report Refused by Department"
                message = f"Incident report for {record.name} has been refused."
                record.send_notification(message, employee, title, model=record._name, res_id=record.id)
                try:
                    store_keepers = self.env.ref("store.group_stock_keeper").users
                    for user in store_keepers:
                        record.send_notification(message=message, user=user, title=title, model=record._name, res_id=record.id)
                        user.notify_success(title=title, message=message)
                except ValueError:
                    pass
                record.message_post(body=f"Incident report {record.name} refused by department.", subtype_xmlid="mail.mt_comment")
                self.env.user.notify_warning(
                    title=_("Incident Refused"),
                    message=_("You refused the incident on behalf of the department."),
                )
            elif action_type == 'dceo_refuse':
                record.refusal_reason = self.reason
                record.state = 'dceo_refused'
                title = "Incident Report Refused by DCEO"
                message = f"Incident report for {record.name} has been refused."
                try:
                    store_keepers = self.env.ref("store.group_stock_keeper").users
                    for user in store_keepers:
                        record.send_notification(message=message, user=user, title=title, model=record._name, res_id=record.id)
                        user.notify_success(title=title, message=message)
                except ValueError:
                    pass
                employee = record.employee_id.user_id
                record.send_notification(message, employee, title, model=record._name, res_id=record.id)
                record.message_post(body=f"Incident report {record.name} refused by DCEO.", subtype_xmlid="mail.mt_comment")
                self.env.user.notify_warning(
                    title=_("Incident Refused"),
                    message=_("You refused the incident as DCEO."),
                )
            elif action_type == 'refuse':
                record.refusal_reason = self.reason
                record.state = 'refused'
                title = "Incident Report Refused"
                message = f"Incident report for {record.name} has been refused."
                employee = record.employee_id.user_id
                record.send_notification(message, employee, title, model=record._name, res_id=record.id)
                try:
                    store_keepers = self.env.ref("store.group_stock_keeper").users
                    for user in store_keepers:
                        record.send_notification(message=message, user=user, title=title, model=record._name, res_id=record.id)
                        user.notify_success(title=title, message=message)
                except ValueError:
                    pass
                record.message_post(body=f"Incident report {record.name} refused.", subtype_xmlid="mail.mt_comment")
                self.env.user.notify_warning(
                    title=_("Incident Refused"),
                    message=_("You refused the incident."),
                )
        elif active_model == 'incident.handle':
            if action_type == 'cancel':
                record.cancellation_reason = self.reason
                record.state = 'cancelled'
                title = "Incident Cancelled"
                message = f"The incident handling for {record.name} has been cancelled."
                record.send_notification(message, record.employee_id.user_id, title, model=record._name, res_id=record.id)
                self.env.user.notify_info(
                    title=_("Incident Cancelled"),
                    message=_("The incident handling has been cancelled."),
                )

class IncidentLine(models.Model):
    _name = 'incident.line'
    _description = 'Incident Line'

    incident_id = fields.Many2one(
        'incident',
        string='Incident Reference',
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
    serial_no = fields.Many2one('stock.lot', string='Serial No', domain="[('product_id', '=', product_id), ('id', 'in', available_lot_ids)]")
    product_code = fields.Char(string='Product Code', related='product_id.default_code', readonly=True)
    quantity_lost = fields.Float(string='Quantity Lost', default=1.0,required=True)
    price_unit = fields.Float(related='product_id.lst_price', string="Price", readonly=True)
    total_price = fields.Float(string='Total Price', compute='_compute_total_price', store=True)
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measure', required=True)
    is_serialized = fields.Boolean(string='Is Serialized', compute='_compute_is_serialized', store=False)
    available_lot_ids = fields.Many2many('stock.lot', string='Available Lots', compute='_compute_available_lot_ids', store=False)

    @api.depends('quantity_lost', 'price_unit')
    def _compute_total_price(self):
        for rec in self:
            rec.total_price = rec.quantity_lost * rec.price_unit

    @api.depends('product_id')
    def _compute_is_serialized(self):
        for rec in self:
            rec.is_serialized = rec.product_id.tracking == 'serial' if rec.product_id else False

    @api.depends('incident_id.employee_id', 'product_id')
    def _compute_available_lot_ids(self):
        for record in self:
            if record.incident_id and record.incident_id.employee_id and record.product_id:
                user_card = self.env['user.card'].search([('employee_id', '=', record.incident_id.employee_id.id)], limit=1)
                if user_card:
                    card_lines = user_card.property_ids.filtered(lambda p: p.product_id == record.product_id and p.lot_id)
                    lot_ids = card_lines.mapped('lot_id.id')
                    record.available_lot_ids = [(6, 0, lot_ids)]
                else:
                    record.available_lot_ids = False
            else:
                record.available_lot_ids = False

    def _get_serial_domain(self):
        if self.incident_id and self.incident_id.employee_id and self.product_id:
            # Get lots from user's card for this product
            user_card = self.env['user.card'].search([('employee_id', '=', self.incident_id.employee_id.id)], limit=1)
            if user_card:
                card_lines = user_card.property_ids.filtered(lambda p: p.product_id == self.product_id and p.lot_id)
                lot_ids = card_lines.mapped('lot_id.id')
                return [('id', 'in', lot_ids)]
            return [('id', '=', False)]
        return [('id', '=', False)]

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.product_uom_id = self.product_id.uom_id
            self.price_unit = self.product_id.lst_price
            # If the product is serialized in the user's card, force qty=1 and reset serial for a fresh choice
            if self.incident_id and self.incident_id.employee_id:
                user_card = self.env['user.card'].search([('employee_id', '=', self.incident_id.employee_id.id)], limit=1)
                if user_card:
                    product_lines = user_card.property_ids.filtered(lambda p: p.product_id == self.product_id and p.lot_id)
                    if product_lines:
                        self.quantity_lost = 1.0
                        self.serial_no = False  # Reset to let user choose

    @api.constrains('product_id', 'quantity_lost', 'serial_no', 'is_serialized')
    def _check_quantity_available(self):
        for rec in self:
            if not rec.product_id or not rec.quantity_lost:
                continue
            if rec.is_serialized:
                if rec.quantity_lost != 1:
                    raise ValidationError("For serialized products, quantity must be 1.")
                if not rec.serial_no:
                    raise ValidationError("Please select a serial number for serialized products.")
            else:
                if rec.quantity_lost > rec.available_in_card:
                    raise ValidationError(_(
                        "The reported quantity (%s) exceeds the available quantity in your card (%s) for product '%s'."
                    ) % (
                        rec.quantity_lost,
                        rec.available_in_card,
                        rec.product_id.display_name
                    ))

    @api.depends('product_id', 'incident_id')
    def _compute_available_in_card(self):
        for rec in self:
            if rec.incident_id and rec.incident_id.employee_id:
                user_card = self.env['user.card'].search([('employee_id', '=', rec.incident_id.employee_id.id)], limit=1)
                if user_card:
                    product_lines = user_card.property_ids.filtered(lambda p: p.product_id == rec.product_id)
                    if product_lines:
                        if rec.is_serialized:
                            rec.available_in_card = len(product_lines.filtered(lambda p: p.lot_id))
                        else:
                            rec.available_in_card = sum(product_lines.filtered(lambda p: not p.lot_id).mapped('quantity'))
                    else:
                        rec.available_in_card = 0.0
                else:
                    rec.available_in_card = 0.0
            else:
                rec.available_in_card = 0.0

    @api.depends('incident_id.employee_id')
    def _compute_allowed_products(self):
        for record in self:
            record.allowed_product_ids = False
            if record.incident_id and record.incident_id.employee_id:
                user_card = self.env['user.card'].search([('employee_id', '=', record.incident_id.employee_id.id)], limit=1)
                record.allowed_product_ids = user_card.property_ids.mapped('product_id') if user_card else False


class IncidentType(models.Model):
    _name = 'incident.type'
    _description = 'Incident Type'
    _rec_name = 'name'

    name = fields.Char(string='Name', required=True)
    description = fields.Text(string='Description')
    active = fields.Boolean(string='Active', default=True)