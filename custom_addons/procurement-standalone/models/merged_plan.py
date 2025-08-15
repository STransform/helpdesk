from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import datetime

class AnnualProcurementPlan(models.Model):
    _name = 'annual.procurement.plan'
    _description = 'procurement Plan' 
    _inherit = ['mail.thread', 'mail.activity.mixin']

    @api.model
    def year_selection(self):
        """
        Generate list of years for selection field.
        
        Returns:
            list: List of tuples containing (year, year) for next 10 years
        """
        year = datetime.now().year
        list_of_years = []

        for i in range(10):
            list_of_years.append((str(year),str(year)))
            year += 1

        return list_of_years 

    name = fields.Char(string="Plan", compute="_compute_name", store=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, default=lambda self: self._get_employee(), readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', related='employee_id.department_id', store=True, readonly=True)
    date_requested = fields.Date(string="Plan Date", default=fields.Date.context_today, readonly=True)
    requested_by = fields.Many2one('res.users', string="Plan by", default=lambda self: self.env.user, readonly=True)
    refusal_reason = fields.Text(string="Refusal Reason", readonly=True, track_visibility='onchange')


    # I want to fetch plans by comparing current year with the year in the procurement plan
    approved_plans = fields.Many2many(
        'procurement.plan.yearly', 
        compute='_compute_approved_plans',
        store=True
    )
    description = fields.Text(string='Description')
    attachment_ids = fields.Many2many(
        'ir.attachment', string='Attachments',
        help="Attach documents related to this education program.",
        required=True,
    )
    year = fields.Selection(year_selection,string="Year", required=True)
    state = fields.Selection(
        string='State',
        selection=[('draft', 'Draft'),('processing', 'Processing'), ('dceo_approved', "DCEO Approved"), ('consolidate', 'Consolidated'), ('approved', 'Approved'), ('rejected', 'Rejected')],
        default='draft',
        store=True,
    )

    is_creator = fields.Boolean(string="Is Creator", compute='_compute_is_creator')


    #  i want to fetch plans in approved_plans field by comparing current year with the year in the procurement plan
    @api.depends('year')
    def _compute_approved_plans(self):
        for record in self:
            if record.year:
                record.approved_plans = self.env['procurement.plan.yearly'].search([
                    ('year', '=', record.year),
                    ('state', '=', 'checked')
                ])
            else:
                record.approved_plans = False  # Ensure it's cleared if no year is set

    # def unlink(self):
    #     for record in self:
    #         if record.state not in ['draft', 'rejected']:
    #             raise ValidationError("You cannot delete a record that in processing and approved state")
    #     return super(AnnualProcurementPlan, self).unlink()


    @api.constrains('employee_id')
    def _check_employee_department(self):
        for record in self:
            if not record.employee_id.department_id:
                raise ValidationError("Employee must have a department")
 
            
    @api.depends('create_uid')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid == self.env.user

    def _get_employee(self):
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)


    @api.model
    def send_notification(self, message, user, title,model,res_id):
        """
        Send a notification to a specific user.
        
        Args:
            message (str): The notification message
            user (res.users): The user to notify
            title (str): The notification title
            model (str): The model name
            res_id (int): The record ID
        """
        self.env['custom.notification'].create({
            'title': title,
            'message': message,
            'user_id': user.id,
            'action_model':model,
            'action_res_id': res_id
        })


    @api.depends('year')
    def _compute_name(self):
        for record in self:
            record.name = f"Annual Procurement Plan for ({record.year})" if record.year else f"New"



    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Plan should not be duplicated!')
    ]


    
    def action_submit_plan(self):
        for record in self:
            record.state = 'processing'
            
            # for notification
            ceo = self.env.ref("purchase.group_dceo").users
            title = "Procurement Plan Submitted"
            message = f"Procurement plan for {self.year} is submitted"
            for user in ceo:
                self.send_notification(message, user, title, model = self._name, res_id = self.id)



    def action_by_dceo_approve(self):
        for record in self:
            record.state = 'dceo_approved'

            title = "Procurement Plan Consodilation Approval Request"
            message = f"Procurement plan for {self.year} is approved by DCEO"
            dceo = self.env.ref("purchase.group_planning").users
            for user in dceo:
                self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
                self.env.user.notify_success(title=title, message=message)


    def action_condsolidate(self):
        for record in self:
            record.state = 'consolidate'
            title = "Procurement Plan is Consolidated"
            message = f"Procurement plan for {self.year} is consolidated"
            dceo = self.env.ref("purchase.group_ceo").users
            for user in dceo:
                self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
                self.env.user.notify_success(title=title, message=message)

    def action_by_dceo_refuse_request(self):
            """ Open the refusal reason wizard. """
            return {
                'type': 'ir.actions.act_window',
                'name': 'Refuse Request',
                'res_model': 'procurement.plan.refusal.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'active_model': self._name,  # Automatically set the current model
                    'active_id': self.id,  # Automatically set the record ID
                },
            } 

    def action_by_ceo_refuse_request(self):
        for record in self:
            record.state = 'rejected'
            
            title = "Procurement Plan is Refused"
            message = f"procurement plan for {self.year} is refused by CEO"
            user = self.create_uid
            self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
            self.env.user.notify_success(title=title, message=message)   

    
    def action_by_ceo_request_approval(self):
        for record in self:
            # Approve the current procurement plan
            record.state = 'approved'

            # Approve all related approved_plans
            if record.approved_plans:
                record.approved_plans.sudo().write({'state': 'approved'})

            # Send notification
            title = "Procurement Plan is Approved"
            message = f"Procurement Plan {record.year} is Approved by CEO"
            user = record.create_uid

            record.send_notification(
                message=message,
                user=user,
                title=title,
                model=record._name,
                res_id=record.id
            )
            record.env.user.notify_success(title=title, message=message)


    def action_by_ceo_refuse_request(self):
            """ Open the refusal reason wizard. """
            return {
                'type': 'ir.actions.act_window',
                'name': 'Refuse Request',
                'res_model': 'procurement.plan.refusal.wizard',
                'view_mode': 'form',
                'target': 'new',
                'context': {
                    'active_model': self._name,  # Automatically set the current model
                    'active_id': self.id,  # Automatically set the record ID
                },
            }