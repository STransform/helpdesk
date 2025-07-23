from odoo import models, fields

class PromotionApproved(models.Model):
    _name = 'promotion.approved'
    _description = 'Approved Promotion'

    request_name = fields.Char(string='Request Name', required=True)
    related_recruitment_id = fields.Many2one('hr.recruitments', string='Related Recruitment')
    requested_by = fields.Many2one('res.users', string='Requested By')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], string='State', default='draft')
    job_position_id = fields.Many2one('hr.job', string='Job Position')
    number_of_recruits = fields.Integer(string='Number of Recruits')
    description = fields.Text(string='Description')



    def action_post_promotion(self):
        """
        Opens a modal to prompt for the vacancy's start and end dates 
        before creating a record in the internal.vacancy model.
        """
        job_title = self.request_name
        posted_by = self.env.user.name

        # Open the modal form view
        return {
            'type': 'ir.actions.act_window',
            'name': 'Post Vacancy',
            'res_model': 'internal.vacancy',
            'view_mode': 'form', 
            'view_id': self.env.ref('employee_promotion.internal_vacancy_view_form').id,  # Replace with your form view ID
            'target': 'new',
            'context': {
                'default_name': job_title,
                'default_job_description': "This Position is open for Application",
                'default_posted_by': posted_by,
                'default_job_position_id': self.job_position_id.id,
                'default_number_of_recruits': self.number_of_recruits,
            },
        }