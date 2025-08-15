from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import datetime

class ProcurementPlanYearly(models.Model):
    _name = 'procurement.plan.yearly'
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
    procurement_plans = fields.One2many('procurement.plan.types', 'procurement_id', string='Procurement Plans')
    refusal_reason = fields.Text(string="Refusal Reason", readonly=True, track_visibility='onchange')
    procurement_plans_round2 = fields.One2many('procurement.plan.round2', 'procurement_id', string='Procurement Plans Round 2')
    procurement_plans_round3 = fields.One2many('procurement.plan.round3', 'procurement_id', string='Procurement Plans Round 3')
    procurement_plans_round_four = fields.One2many('procurement.plan.round4', 'procurement_id', string='Procurement Plans Round 4')

    description = fields.Text(string='Description')
    attachment_ids = fields.Many2many(
        'ir.attachment', string='Attachments',
        help="Attach documents related to this education program.",
    )
    year = fields.Selection(year_selection,string="Year", required=True)

    state = fields.Selection(
        string='State',
        selection=[('draft', 'Draft'),('processing', 'Processing'),('checked', 'Checked'), ('approved', 'Approved'), ('rejected', 'Rejected')],
        default='draft',
        store=True,
    )

    is_creator = fields.Boolean(string="Is Creator", compute='_compute_is_creator')
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id.id)
    total_estimated_amount_round1 = fields.Monetary(string="Total Estimated Amount", compute="_compute_total_estimated_amount", store=True)
    total_estimated_amount_round2 = fields.Monetary(string="Total Estimated Amount", compute="_compute_total_estimated_amount_round2", store=True)
    total_estimated_amount_round3 = fields.Monetary(string="Total Estimated Amount", compute="_compute_total_estimated_amount_round3", store=True)
    total_estimated_amount_round4 = fields.Monetary(string="Total Estimated Amount", compute="_compute_total_estimated_amount_round4", store=True)


    # @api.constrains('procurement_plans', 'procurement_plans_round2', 'procurement_plans_round3', 'procurement_plans_round_four')
    # def _check_procurement_quarters(self):
    #     for record in self:
    #         if not record.procurement_plans or not record.procurement_plans_round2 or not record.procurement_plans_round3 or not record.procurement_plans_round_four:
    #             raise ValidationError("Each quarter (Quarter 1, Quarter 2,  Quarter 3, and Quarter 4) must have at least one procurement plan.")

                
    # def unlink(self):
    #     for record in self:
    #         if record.state not in ['draft', 'rejected']:
    #             raise ValidationError("You cannot delete a record that in processing and approved state")
    #     return super(ProcurementPlanYearly, self).unlink()

    @api.depends('procurement_plans.estimated_total_price')
    def _compute_total_estimated_amount(self):
        for record in self:
            record.total_estimated_amount_round1 = sum(record.procurement_plans.mapped('estimated_total_price'))


    @api.depends('procurement_plans_round2.estimated_total_price')
    def _compute_total_estimated_amount_round2(self):
        for record in self:
            record.total_estimated_amount_round2 = sum(record.procurement_plans_round2.mapped('estimated_total_price'))

    
    @api.depends('procurement_plans_round3.estimated_total_price')
    def _compute_total_estimated_amount_round3(self):
        for record in self:
            record.total_estimated_amount_round3 = sum(record.procurement_plans_round3.mapped('estimated_total_price'))

        
    @api.depends('procurement_plans_round_four.estimated_total_price')
    def _compute_total_estimated_amount_round4(self):
        for record in self:
            record.total_estimated_amount_round4 = sum(record.procurement_plans_round_four.mapped('estimated_total_price'))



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
            record.name = f"Procurement Plan for {record.department_id.name}  ({record.year})" if record.year and record.department_id else f"New"


    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Plan should not be duplicated!')
    ]


    
    def action_submit_plan(self):
        for record in self:

            # if not record.procurement_plans or not record.procurement_plans_round2 or not record.procurement_plans_round3 or not record.procurement_plans_round_four:
            #     raise ValidationError("Each quarter (Quarter 1, Quarter 2,  Quarter 3, and Quarter 4) must have at least one procurement plan.")

            record.state = 'processing'
            
            # for notification
            ceo = self.env.ref("purchase.group_purchase_manager").users
            title = "Procurement Plan Submitted"
            message = f"Procurement plan for {self.year} is submitted"
            for user in ceo:
                self.send_notification(message, user, title, model = self._name, res_id = self.id)


    def action_by_ceo_request_approval(self):
        for record in self:
            record.state = 'checked'
            # send notification to the employee
            title = "Procurement Plan is Checked by purchase"
            message = f"Procurement Plan {self.year} is Cheked"
            user = self.create_uid
            self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
            self.env.user.notify_success(title=title, message=message)   



    def action_by_ceo_refuse_request(self):
        for record in self:
            record.state = 'rejected'
            
            title = "Procurement Plan is Refused"
            message = f"procurement plan for {self.year} is refused"
            user = self.create_uid
            self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
            self.env.user.notify_success(title=title, message=message)   



    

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