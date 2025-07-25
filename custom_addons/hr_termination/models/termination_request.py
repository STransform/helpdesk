from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import date, timedelta

class TerminationRequest(models.Model):
    _name = 'termination.request'
    _description = 'Termination Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(
        string="Request Name",
        required=True,
        readonly=True,
        default="New"
    )
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, default=lambda self: self._get_employee(), readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', related='employee_id.department_id', store=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', related='employee_id.parent_id', store=True)
    termination_date = fields.Date(string='Termination Date', required=True)
    reason = fields.Html(string='Letter', required=True)
    job_id = fields.Many2one('hr.job', string='Job Position', related='employee_id.job_id', store=True)
    refusal_reason = fields.Text(string="Refusal Reason", readonly=True, track_visibility='onchange')
    state = fields.Selection(
        string='State',
        selection=[('draft', 'Draft'), ('requested', 'Requested'), ('manager', "Manager Approved"), ('ceo_approved', "CEO Approved"), ('approved', 'Approved'), ('refused', 'Refused')],
        default='draft',
        store=True,
    )
    manager_comment = fields.Html(string='Manager Comment')
    ceo_comment = fields.Html(string='CEO Comment')
    manager_approved = fields.Boolean(string='Manager Approved', compute='_compute_manager_approved', store=True)
    ceo_approved = fields.Boolean(string='CEO Approved', compute='_compute_ceo_approved', store=True)


    is_manager = fields.Boolean(
        string='Is Manager',
        compute='_compute_is_manager',
        store=False
    )
    is_creator = fields.Boolean(string="Is Creator", compute="_compute_is_creator", store=False)



    # termination date cannot be earlier than the current date
    @api.constrains('termination_date')
    def _check_end_date(self):
        for record in self:
            if record.termination_date and record.termination_date <= fields.Date.today():
                raise UserError("Termination Date cannot be earlier and the same than the current date.")



    @api.depends('create_uid')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid.id == self.env.user.id

    @api.onchange('manager_id', 'state')
    def _compute_manager_approved(self):
        for record in self:
            if record.state == 'manager':
                record.manager_approved = True
            else:
                record.manager_approved = False

    @api.onchange('state')
    def _compute_ceo_approved(self):
        for record in self:
            if record.state == 'ceo_approved':
                record.ceo_approved = True
            else:
                record.ceo_approved = False



    @api.depends('manager_id')
    def _compute_is_manager(self):
        for record in self:
            record.is_manager = record.manager_id.user_id.id == self.env.uid



    @api.model_create_multi
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            employee = self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
            if not employee:
                raise UserError("No employee is assigned to the current user.")
            
            new_name = f"Termination Request for {employee.name}"
            vals['name'] = new_name
        return super(TerminationRequest, self).create(vals)
    
    def _get_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)

    # add notification function 
    @api.model
    def send_notification(self, message, user, title, model,res_id):
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model': model,
            'action_res_id': res_id
        })

        # ## call this way
        # self.send_notification(message=message, user=self.delegatee_user, title=title, model=self._name, res_id=self.id)

    def action_by_service_request_approval(self):
        for record in self:
            record.state = 'manager'
            # send notification to the director
            director = self.env.ref("user_group.group_ceo").users
            title = "Termination Request"
            message = f"Termination Request for {record.employee_id.name} has been approved by the service."
            for user in director:
                self.send_notification(message = message, user = user, title = title, model = self._name, res_id = self.id) 



    def action_by_ceo_request_approval(self):
        for record in self:
            record.state = 'ceo_approved'
            # send notification to the dceo
            dceo = self.env.ref("user_group.group_hr_director").users
            title = "Termination Request"
            message = f"Termination Request for {record.employee_id.name} has been approved by CEO."
            for user in dceo:
                self.send_notification(message, user, title, model = self._name, res_id = self.id) 
            
    

    def action_by_director_request_approval(self):
        for record in self:
            record.state = 'approved'
            # send notification to the employee
            title = "Termination Request"
            message = f"Your Termination has been approved!."
            self.send_notification(message, record.employee_id.user_id, title, model = self._name, res_id = self.id)
            record._create_clearance()
           

    def action_by_ceo_refuse_request(self):
        """ Open the refusal reason wizard. """
        return {
            'type': 'ir.actions.act_window',
            'name': 'Refuse Request',
            'res_model': 'hr.termination.refusal.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_model': self._name,  # Automatically set the current model
                'active_id': self.id,  # Automatically set the record ID
            },
        }  


    def action_request_termination(self):
        for record in self:
            record.state = 'requested'
            service_manager = record.manager_id.user_id
            title = "Termination Request"
            message = f"{record.employee_id.name} Requested Termination"
            self.send_notification(message, service_manager, title, model = self._name, res_id = self.id)


    def _create_clearance(self):
            """Automatically create a promotion in the promotion.approved model."""
            clerance_id = self.env['employee.clearance'].sudo().create({
                'name': self.name,  # Customize this as needed
                'employee_id': self.employee_id.id,  # Optional: Add a link to the recruitment request
                'department_id': self.department_id.id,
                'employee_reason': self.reason,
                'date_requested': self.create_date,
            }).id
              # Prepare the message
            message = f"The CEO has approved this employee's termination request. Please review and approve the clearance process."
            
            # Get the users in the group "group_department_approval"
            department_group = self.env.ref('user_group.group_department_manager').users
            if department_group:
                for user in department_group:
                    # Send notification to each user in the department approval group
                    self.send_notification(message=message, user=user, title=self._description, model='employee.clearance', res_id=clerance_id)
                    
            
            # Notify the employee (optional, if you still want to notify the employee as well)




