from odoo import tools
from odoo import api, fields, models

class HelpdeskRatingReport(models.Model):
    _name = "helpdesk.rating.report"
    _auto = False
    _description = "Helpdesk Rating Analysis"

    rating = fields.Selection([
        ('0', 'Not Rated'),
        ('1', '1 Star'),
        ('2', '2 Stars'),
        ('3', '3 Stars'),
        ('4', '4 Stars'),
        ('5', '5 Stars'),
    ], string='Rating', readonly=True)
    create_date = fields.Datetime('Date', readonly=True)
    res_model = fields.Char('Support Type', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                SELECT
                    row_number() OVER () as id,
                    rating,
                    create_date,
                    res_model
                FROM (
                    SELECT rating, create_date, 'NID Support' as res_model FROM ticket_helpdesk WHERE rating IS NOT NULL AND rating != '0'
                    UNION ALL
                    SELECT rating, create_date, 'Cloud Support' as res_model FROM ticket_helpdesk_cloud WHERE rating IS NOT NULL AND rating != '0'
                    UNION ALL
                    SELECT rating, create_date, 'Software Support' as res_model FROM ticket_helpdesk_software WHERE rating IS NOT NULL AND rating != '0'
                ) as unified_tickets
            )
        """ % self._table)
