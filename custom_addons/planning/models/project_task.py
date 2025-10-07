from odoo import api, fields, models, _

class ProjectTask(models.Model):
    _inherit = 'project.task'

    expected_result = fields.Html(string='Expected Result', sanitize_attributes=False)