from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class StoreQualityInspection(models.Model):
    asset_transfer_id = fields.Many2one(
        "store.asset.transfer",
        string="Asset Transfer",
        tracking=True,
        help="Optional link to the asset transfer that triggered this inspection."
    )
    _name = "store.quality.inspection"
    _description = "Store Quality Inspection"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc"

    name = fields.Char(
        string="Reference",
        default="New",
        readonly=True,
        copy=False,
        tracking=True,
    )
    template_id = fields.Many2one(
        "store.quality.checklist.template",
        string="Checklist Template",
        compute="_compute_template_id",
        store=True,
        tracking=True,
    )
    product_id = fields.Many2one("product.product", string="Product", required=True, tracking=True)
    return_line_id = fields.Many2one(
        "store.return.line",
        string="Store Return Line",
        tracking=True,
        help="Optional link to the store return line that triggered this inspection.",
    )
    store_return_id = fields.Many2one(
        "store.return",
        string="Store Return",
        related="return_line_id.return_id",
        store=True,
        tracking=True,
        help="Optional link to the store return that triggered this inspection.",
    )
    employee_id = fields.Many2one("hr.employee", string="Employee", tracking=True)
    inspector_id = fields.Many2one(
        "res.users",
        string="Inspector",
        default=lambda self: self.env.user,
        tracking=True,
        required=True,
    )
    storekeeper_id = fields.Many2one(
        "res.users",
        string="Store Keeper",
        help="Store keeper who will receive the inspection report.",
        tracking=True,
    )
    state = fields.Selection(
        [
            ("ongoing", "Ongoing"),
            ("submitted", "Submitted"),
        ],
        string="Status",
        default="ongoing",
        tracking=True,
    )
    date_started = fields.Datetime(
        string="Started On", default=fields.Datetime.now, tracking=True
    )
    submitted_on = fields.Datetime(string="Submitted On", readonly=True, tracking=True)
    line_ids = fields.One2many(
        "store.quality.inspection.line",
        "inspection_id",
        string="Inspection Lines",
        copy=False,
    )
    inspector_notes = fields.Text(string="Inspector Notes")
    attachment_ids = fields.Many2many(
        "ir.attachment",
        "store_quality_inspection_attachment_rel",
        "inspection_id",
        "attachment_id",
        string="Attachments",
    )
    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company, required=True
    )
    # success = fields.Boolean(
    #     compute="_compute_success",
    #     string="Passed",
    #     store=True,
    # )
    is_editable = fields.Boolean(
        compute="_compute_is_editable", string="Is Editable", store=False
    )
    is_assigned_inspector = fields.Boolean(
        string="Is Assigned Inspector",
        compute='_compute_is_assigned_inspector',
        store=False
    )

    @api.depends("product_id")
    def _compute_template_id(self):
        for inspection in self:
            if inspection.product_id:
                template = self.env["store.quality.checklist.template"].search(
                    [("product_id", "=", inspection.product_id.id)], limit=1
                )
                inspection.template_id = template.id if template else False
            else:
                inspection.template_id = False

    # @api.depends("line_ids", "line_ids.is_pass")
    # def _compute_success(self):
    #     for inspection in self:
    #         if not inspection.line_ids:
    #             inspection.success = False
    #         else:
    #             inspection.success = all(line.is_pass for line in inspection.line_ids)

    @api.depends("state", "inspector_id")
    def _compute_is_editable(self):
        user = self.env.user
        for inspection in self:
            inspection.is_editable = (
                inspection.state == "ongoing" and inspection.inspector_id == user
            )

    @api.depends('inspector_id')
    def _compute_is_assigned_inspector(self):
        for record in self:
            record.is_assigned_inspector = record.inspector_id == self.env.user

    @api.onchange("product_id")
    def _onchange_product_id(self):
        if self.product_id:
            template = self.env["store.quality.checklist.template"].search(
                [("product_id", "=", self.product_id.id)], limit=1
            )
            if template and template.line_ids:
                self.line_ids = [(5, 0, 0)] + [
                    self._prepare_line_vals_from_template(line)
                    for line in template.line_ids.sorted("id")
                ]

    def _prepare_line_vals_from_template(self, template_line):
        return (
            0,
            0,
            {
                "template_line_id": template_line.id,
                "name": template_line.name,
                "check_type": template_line.check_type,
            },
        )

    def _get_template_line_commands(self):
        self.ensure_one()
        if not self.template_id:
            return []
        return [
            self._prepare_line_vals_from_template(line)
            for line in self.template_id.line_ids.sorted("id")
        ]

    def _generate_lines_from_template(self):
        for inspection in self:
            if not inspection.template_id:
                continue
            commands = inspection._get_template_line_commands()
            inspection.write({"line_ids": [(5, 0, 0)] + commands})

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('store.quality.inspection') or _('New')
            template_id = vals.get("template_id")
            if template_id and not vals.get("line_ids"):
                template = self.env["store.quality.checklist.template"].browse(template_id)
                vals["line_ids"] = [
                    self._prepare_line_vals_from_template(line)
                    for line in template.line_ids.sorted("id")
                ]
        inspections = super().create(vals_list)
        for inspection in inspections:
            if inspection.template_id and not inspection.line_ids:
                inspection._generate_lines_from_template()
            if inspection.template_id.product_id and not inspection.product_id:
                inspection.product_id = inspection.template_id.product_id
        return inspections

    def write(self, vals):
        user = self.env.user
        allowed_chatter_fields = {
            'message_follower_ids',
            'activity_ids',
        }
        if (
            not self.env.is_superuser()
            and not user.has_group("store.group_stock_keeper")
        ):
            editable_fields = set(vals.keys()) - allowed_chatter_fields
            if editable_fields:
                unauthorized_records = self.filtered(lambda rec: rec.inspector_id != user)
                if unauthorized_records:
                    raise UserError(_("Only the assigned inspector can modify this inspection."))
        if (
            any(record.state == "submitted" for record in self)
            and not user.has_group("store.group_stock_keeper")
        ):
            protected_fields = {
                "line_ids",
                "inspector_notes",
                "template_id",
                "product_id",
                "employee_id",
                "store_return_id",
                "asset_transfer_id",
                "state",
            }
            if protected_fields.intersection(vals.keys()):
                raise UserError(
                    _(
                        "Submitted inspections can only be modified by a store keeper."
                    )
                )
        template_changed = "template_id" in vals
        res = super().write(vals)
        if template_changed:
            for inspection in self:
                inspection._generate_lines_from_template()
        if vals.get('state') == 'submitted':
            for inspection in self:
                if inspection.return_line_id and inspection.return_line_id.return_id:
                    inspection.return_line_id.return_id._check_inspections_done()
                if inspection.asset_transfer_id:
                    inspection.asset_transfer_id.sudo()._check_inspections_done()
        return res

    def action_submit(self):
        self.ensure_one()
        if (
            not self.env.is_superuser()
            and self.inspector_id != self.env.user
        ):
            raise UserError(_("Only the assigned inspector can submit this inspection."))
        self._validate_lines_before_submit()

        summary_parts = [f"Inspection '{self.name}' submitted by {self.inspector_id.name} on {fields.Datetime.now()}:"]
        for line in self.line_ids:
            result = line.result_value or "Not provided"
            if line.check_type == 'boolean':
                result = dict(line._fields['response_boolean'].selection).get(line.response_boolean, "Not provided")
            summary_parts.append(f"- {line.name}: {result}")

        if self.inspector_notes:
            summary_parts.append(f"\nInspector Notes:\n{self.inspector_notes}")

        summary = "\n".join(summary_parts)

        # Update the store return
        if self.store_return_id:
            self.store_return_id.write({
                'inspector_notes': summary,
            })
            self.store_return_id.message_post(
                body=_("Inspection completed and submitted. See inspection notes for details."),
                subject=_("Inspection Submitted"),
                message_type='comment',
                subtype_xmlid='mail.mt_comment',
            )

        self.write({
            "state": "submitted",
            "submitted_on": fields.Datetime.now(),
        })

        # Check if all inspections for the return are submitted
        if self.store_return_id:
            all_inspections = self.env['store.quality.inspection'].search([('store_return_id', '=', self.store_return_id.id)])
            if all(inspection.state == 'submitted' for inspection in all_inspections):
                self.store_return_id.write({'state': 'inspections_done'})

        # Notify storekeeper
        if self.storekeeper_id:
            self.activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=self.storekeeper_id.id,
                summary=_("Review Inspection: %s") % self.product_id.display_name,
                note=_(
                    "Inspection for product '%s' has been submitted. Please review and proceed."
                )
                % (self.product_id.display_name),
            )
        return True

    def action_reset_to_ongoing(self):
        self.ensure_one()
        for inspection in self:
            if not self.env.user.has_group("store.group_stock_keeper"):
                raise UserError(
                    _("Only a store keeper can reopen an inspection.")
                )
            inspection.write({"state": "ongoing", "submitted_on": False})
        return True

    def _validate_lines_before_submit(self):
        """Ensures all required checklist items have a response."""
        for inspection in self:
            missing = []
            invalid = []
            for line in inspection.line_ids:
                if not line.has_response:
                    missing.append(line.name)
                else:
                    # Additional lightweight validation based on check_type
                    if line.check_type == "boolean" and line.response_boolean not in (False, None, "pass", "fail"):
                        invalid.append(_("%s (invalid boolean)") % line.name)
                    elif line.check_type == "numeric":
                        # If user entered something unparsable it would already be False
                        if line.response_number in (False, None):
                            # Treat as missing rather than invalid; skip because already covered by has_response check
                            pass
                        elif line.template_line_id.max_value and line.response_number > line.template_line_id.max_value:
                            invalid.append(
                                _("Value for '%s' must not exceed %s.") % (line.name, line.template_line_id.max_value)
                            )
                    elif line.check_type == "text":
                        # No extra validation for text presently
                        pass
            if missing:
                raise ValidationError(
                    _(
                        "The following required checks are missing responses: %s"
                    )
                    % ", ".join(missing)
                )
            if invalid:
                raise ValidationError(
                    _(
                        "The following checks have invalid responses: %s"
                    )
                    % ", ".join(invalid)
                )

    @api.onchange("return_line_id")
    def _onchange_return_line_id(self):
        if self.return_line_id:
            self.product_id = self.return_line_id.product_id
            self.employee_id = self.return_line_id.return_id.employee_id

    @api.onchange("template_id")
    def _onchange_template_id(self):
        if self.template_id and self.template_id.product_id and not self.product_id:
            self.product_id = self.template_id.product_id
        if self.template_id:
            commands = self._get_template_line_commands()
            self.line_ids = [(5, 0, 0)] + commands

    @api.onchange("product_id")
    def _onchange_product_id(self):
        if self.product_id:
            template = self.env["store.quality.checklist.template"].search(
                [("product_id", "=", self.product_id.id)], limit=1
            )
            if template:
                self.template_id = template.id
                commands = self._get_template_line_commands()
                self.line_ids = [(5, 0, 0)] + commands
            else:
                self.template_id = False
                self.line_ids = [(5, 0, 0)]
        else:
            self.template_id = False
            self.line_ids = [(5, 0, 0)]


class StoreQualityInspectionLine(models.Model):
    _name = "store.quality.inspection.line"
    _description = "Quality Inspection Line"
    _order = "id"

    inspection_id = fields.Many2one(
        "store.quality.inspection",
        string="Inspection",
        required=True,
        ondelete="cascade",
    )
    template_line_id = fields.Many2one(
        "store.quality.checklist.line",
        string="Template Item",
        ondelete="restrict",
    )
    # sequence = fields.Integer(string="Sequence", default=10)
    name = fields.Char(string="Check")
    check_type = fields.Selection(
        [
            ("boolean", "Pass/Fail"),
            ("numeric", "Numeric"),
            ("text", "Text"),
            ("attachment", "Attachment"),
        ],
    )
    response_boolean = fields.Selection(
        [("pass", "Pass"), ("fail", "Fail")],
        string="Result",
    )
    response_number = fields.Float(string="Result", default=False)
    response_text = fields.Text(string="Result")
    # Unified virtual result field to expose a single editable column in the UI
    # regardless of underlying response type. It is NOT stored; it simply
    # proxies to one of the concrete response_* fields based on check_type.
    result_value = fields.Char(
        string="Result",
        compute="_compute_result_value",
        inverse="_inverse_result_value",
        store=False,
        help=(
            "Unified value used by custom widget. For boolean types returns 'pass' or 'fail'. "
            "For numeric types returns the string form of the float (or empty). For text types returns the text."
        ),
    )
    has_response = fields.Boolean(
        string="Has Response",
        compute="_compute_has_response",
        store=False,
    )

    @api.depends(
        "check_type",
        "response_boolean",
        "response_number",
        "response_text",
    )
    def _compute_has_response(self):
        for line in self:
            if line.check_type == "boolean":
                line.has_response = bool(line.response_boolean)
            elif line.check_type == "numeric":
                # Consider any number (including 0.0) as a response, only None/False meaning no input
                line.has_response = line.response_number not in (False, None)
            elif line.check_type == "text":
                line.has_response = bool(line.response_text)
            else:
                line.has_response = False

    # ------------------------------------------------------------------
    # Unified result compute / inverse
    # ------------------------------------------------------------------
    @api.depends("check_type", "response_boolean", "response_number", "response_text")
    def _compute_result_value(self):
        for line in self:
            if line.check_type == "boolean":
                line.result_value = line.response_boolean or False
            elif line.check_type == "numeric":
                if line.response_number not in (False, None):
                    # Use repr style that matches user input simplicity
                    line.result_value = str(line.response_number)
                else:
                    line.result_value = False
            elif line.check_type == "text":
                line.result_value = line.response_text or False
            else:
                line.result_value = False

    def _clear_all_responses(self):
        for line in self:
            line.response_boolean = False
            line.response_number = False
            line.response_text = False

    def _inverse_result_value(self):
        for line in self:
            value = line.result_value
            # If check_type changed externally, we always clear first
            line._clear_all_responses()
            if not value:
                continue  # Nothing to set
            if line.check_type == "boolean":
                v = (value or "").strip().lower()
                if v in ("pass", "p", "true", "1", "yes", "y"):
                    line.response_boolean = "pass"
                elif v in ("fail", "f", "false", "0", "no", "n"):
                    line.response_boolean = "fail"
                else:
                    # Fallback: keep empty to avoid invalid state; could raise ValidationError if desired
                    line.response_boolean = False
            elif line.check_type == "numeric":
                try:
                    line.response_number = float(value)
                except (TypeError, ValueError):
                    line.response_number = False
            elif line.check_type == "text":
                line.response_text = value
            # Other types (e.g., attachment future) ignored here

    # ------------------------------------------------------------------
    # Future Enhancements (not implemented yet):
    #  * Add support for 'attachment' type: custom widget variant showing a many2many binary thumbnail / upload.
    #  * Color-coded display (e.g., Pass = green badge, Fail = red badge) via small QWeb/OWL styling.
    #  * Numeric validation ranges (min/max) re-introduced if business rules require.
    #  * Per-line comments or rich-text notes using a popover launched from the unified cell.
    #  * Batch fill actions (e.g., set all empty boolean lines to Pass).
    #  * Performance optimization: mark widget as readonly when parent inspection state != 'ongoing'.
    # ------------------------------------------------------------------

    @api.depends(
        "check_type",
        "response_boolean",
        "response_number",
        "response_text",
    )
    def _compute_is_pass(self):
        for line in self:
            if line.check_type == "boolean":
                if not line.has_response:
                    line.is_pass = False
                else:
                    line.is_pass = line.response_boolean
            elif line.check_type == "numeric":
                if not line.has_response:
                    line.is_pass = False
                else:
                    line.is_pass = True
            else:
                if not line.has_response:
                    line.is_pass = False
                else:
                    line.is_pass = True

