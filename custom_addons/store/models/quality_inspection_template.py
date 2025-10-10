from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class StoreQualityChecklistTemplate(models.Model):
    _name = "store.quality.checklist.template"
    _description = "Quality Checklist Template"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"
    _sql_constraints = [
        ('unique_product', 'unique(product_id)', 'A template already exists for this product.'),
    ]

    name = fields.Char(required=True, tracking=True)
    product_id = fields.Many2one(
        "product.product",
        string="Product",
        required=True,
        tracking=True,
        help="Restrict template usage to this product. Leave empty to allow any product.",
    )
    line_ids = fields.One2many(
        "store.quality.checklist.line",
        "template_id",
        string="Checklist Items",
    )
    # description = fields.Html(string="Instructions")

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.name = self.product_id.display_name

    def copy(self, default=None):
        default = dict(default or {}, name=_("%s (copy)") % self.name)
        return super().copy(default)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'product_id' in vals and not vals.get('name'):
                product = self.env['product.product'].browse(vals['product_id'])
                vals['name'] = product.display_name
        return super().create(vals_list)


class StoreQualityChecklistLine(models.Model):
    _name = "store.quality.checklist.line"
    _description = "Quality Checklist Template Line"
    _order = "id"

    template_id = fields.Many2one(
        "store.quality.checklist.template",
        string="Template",
        ondelete="cascade",
        required=True,
    )
    name = fields.Char(string="Name", store=True)
    # description = fields.Char(required=True, string="Check Item")
    check_type = fields.Selection(
        [
            ("boolean", "Pass/Fail"),
            ("numeric", "Numeric"),
            ("text", "Text"),
            # ("attachment", "Attachment"),
        ],
        required=True,
        default="boolean",
    )
    min_value = fields.Float(string="Min Value")
    max_value = fields.Float(string="Max Value")
    is_required = fields.Boolean(
        string="Required",
        help="If enabled, inspectors must provide a response before submission.",
    )
    notes = fields.Char(string="Guidance")

    @api.constrains("min_value", "max_value", "check_type")
    def _check_numeric_bounds(self):
        for line in self:
            if line.check_type != "numeric":
                continue
            if line.min_value and line.max_value and line.min_value > line.max_value:
                raise ValidationError(
                    _("Minimum value cannot be greater than maximum value for numeric checks.")
                )