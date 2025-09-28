from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class StoreQualityInspection(models.Model):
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
    store_return_id = fields.Many2one(
        "store.return",
        string="Store Return",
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
            ) or user.has_group("store.group_stock_keeper")

    @api.constrains("template_id", "product_id")
    def _check_template_product(self):
        for inspection in self:
            template_product = inspection.template_id.product_id
            if template_product and inspection.product_id and template_product != inspection.product_id:
                raise ValidationError(
                    _(
                        "Template '%s' is restricted to product '%s'."
                    )
                    % (inspection.template_id.name, template_product.display_name)
                )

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

    @api.model
    def create(self, vals):
        if vals.get("name") in (False, "New"):
            vals["name"] = self.env["ir.sequence"].next_by_code(
                "store.quality.inspection"
            ) or "New"
        template_id = vals.get("template_id")
        if template_id and not vals.get("line_ids"):
            template = self.env["store.quality.checklist.template"].browse(template_id)
            vals["line_ids"] = [
                self._prepare_line_vals_from_template(line)
                for line in template.line_ids.sorted("id")
            ]
        inspection = super().create(vals)
        if inspection.template_id and not inspection.line_ids:
            inspection._generate_lines_from_template()
        if inspection.template_id.product_id and not inspection.product_id:
            inspection.product_id = inspection.template_id.product_id
        return inspection

    def write(self, vals):
        if (
            any(record.state == "submitted" for record in self)
            and not self.env.user.has_group("store.group_stock_keeper")
        ):
            protected_fields = {
                "line_ids",
                "inspector_notes",
                "template_id",
                "product_id",
                "employee_id",
                "store_return_id",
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
        return res

    def action_submit(self):
        for inspection in self:
            if inspection.state != "ongoing":
                raise UserError(_("Only ongoing inspections can be submitted."))
            if not (
                inspection.inspector_id == self.env.user
                or self.env.user.has_group("store.group_stock_keeper")
            ):
                raise UserError(
                    _("Only the assigned inspector or a store keeper can submit this inspection.")
                )
            if (
                inspection.store_return_id
                and self.search_count(
                    [
                        ("id", "!=", inspection.id),
                        ("store_return_id", "=", inspection.store_return_id.id),
                        ("state", "=", "submitted"),
                    ]
                )
            ):
                raise ValidationError(
                    _("A submitted inspection already exists for this store return.")
                )
            inspection._validate_lines_before_submit()
            inspection.write(
                {
                    "state": "submitted",
                    "submitted_on": fields.Datetime.now(),
                }
            )
        return True

    def action_reset_to_ongoing(self):
        for inspection in self:
            if not self.env.user.has_group("store.group_stock_keeper"):
                raise UserError(
                    _("Only a store keeper can reopen an inspection.")
                )
            inspection.write({"state": "ongoing", "submitted_on": False})
        return True

    def _validate_lines_before_submit(self):
        for inspection in self:
            missing = []
            for line in inspection.line_ids:
                if not line.has_response:
                    missing.append(line.name)
            if missing:
                raise ValidationError(
                    _(
                        "The following required checks are missing responses: %s"
                    )
                    % ", ".join(missing)
                )

    @api.onchange("store_return_id")
    def _onchange_store_return_id(self):
        if self.store_return_id:
            self.employee_id = self.store_return_id.employee_id.id
            if (
                not self.product_id
                and len(self.store_return_id.return_line_ids) == 1
            ):
                self.product_id = self.store_return_id.return_line_ids.product_id.id
        else:
            self.employee_id = False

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
        required=True,
        ondelete="restrict",
    )
    # sequence = fields.Integer(string="Sequence", default=10)
    name = fields.Char(string="Check", required=True)
    check_type = fields.Selection(
        [
            ("boolean", "Pass/Fail"),
            ("numeric", "Numeric"),
            ("text", "Text"),
            ("attachment", "Attachment"),
        ],
        required=True,
    )
    response_boolean = fields.Selection(
        [("pass", "Pass"), ("fail", "Fail")],
        string="Result",
    )
    response_number = fields.Float(string="Result", default=True)
    response_text = fields.Text(string="Result")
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
                line.has_response = line.response_number is not False
            elif line.check_type == "text":
                line.has_response = bool(line.response_text)
            else:
                line.has_response = False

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

