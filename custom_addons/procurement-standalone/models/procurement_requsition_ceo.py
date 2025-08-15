from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import date
class PurchaseRequisition(models.Model):
    _name = "purchase.requisition.ceo"
    _description = "Manage Purchase Requisition"
    _inherit = ["mail.thread"]  # To enable chatter functionality

    name = fields.Char(string="Requisition Reference", default="New", readonly=True, copy=False)
    procurement_demand_id = fields.One2many('procurement.demands.ceo', 'requsition_id',  string='Demands')
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, default=lambda self: self._get_employee(), readonly=True)
    department_id = fields.Many2one('hr.department', string='Department', related='employee_id.department_id', store=True, readonly=True)
    requested_by = fields.Many2one('res.users', string="Requested By", default=lambda self: self.env.user, readonly=True)
    date_requested = fields.Date(string="Requested Date", default=fields.Date.context_today, readonly=True)
    is_from_annual_plan = fields.Boolean(string="Is From Annual Plan?", default=False)
    reason = fields.Text(string="Rejection Reason", track_visibility="onchange")
    state = fields.Selection([
        ('draft', "Draft"),
        ('processing', "Processing"),
        ('dceo_approved', "DCEO Approved"),
        ('approved', "Approved"),
        ('rejected', "Rejected"),
    ], string="State", default="draft", track_visibility="onchange")
    refusal_reason = fields.Text(string="Refusal Reason", readonly=True, track_visibility='onchange')
    total_estimated_amount = fields.Monetary(string="Total Estimated Amount", compute="_compute_total_estimated_amount", store=True)
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id.id)
    is_requested_pr = fields.Boolean(string="Is Requested PR?", default=False)
    is_creator = fields.Boolean(string="Is Creator", compute='_compute_is_creator')
    # check box to choose which dceo? dceo or dceo2
    is_technical_dceo = fields.Boolean(string="Is it DCEO of technical Division?", default=False)
    dceo_name = fields.Many2one('res.users', string="DCEO Name")
    ceo_name = fields.Many2one('res.users', string="CEO Name")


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

    # validate if the employee have the department if not raise an error
    @api.constrains('employee_id')
    def _check_employee_department(self):
        for record in self:
            if not record.employee_id.department_id:
                raise ValidationError("Employee must have a department")

    @api.depends('create_uid')
    def _compute_is_creator(self):
        for record in self:
            record.is_creator = record.create_uid == self.env.user



    @api.depends('procurement_demand_id.estimated_cost')
    def _compute_total_estimated_amount(self):
        for requisition in self:
            requisition.total_estimated_amount = sum(
                line.estimated_cost for line in requisition.procurement_demand_id
            )



    def _get_employee(self):
        #validate if the user have an employee record
        if not self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1):
            raise UserError("You must have an employee record to create a purchase requisition")
        return self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)


    @api.model
    def create(self, vals):
        # Assign sequence only when the record is saved
        if 'name' not in vals or not vals.get('name'):
            vals['name'] = self.env['ir.sequence'].next_by_code('purchase.requisition') or '/'
        return super(PurchaseRequisition, self).create(vals)

    
    def action_submit_plan_pr(self):
        for record in self:
            if not record.procurement_demand_id:
                raise ValidationError("You must add at least one procurement demand before requesting.")
            
            record.state = 'processing'
            record.is_requested_pr = True
            # for notification
            users = self.env.ref("purchase.group_purchase_manager").users
            title = "Purchase Request Submitted to Purchase Team"
            message = f"Purchase Request {self.name} is submitted"
            for user in users:
                self.send_notification(message, user, title, model = self._name, res_id = self.id)





    def action_submit_plan(self):
        for record in self:
            if not record.procurement_demand_id:
                raise ValidationError("You must add at least one procurement demand before requesting.")
            
            record.state = 'processing'
            record.is_requested_pr = True
            if record.is_technical_dceo:
                record.state = 'processing'
                # for notification
                ceo = self.env.ref("purchase.group_dceo_technical").users
                title = "Procurement Request Submitted"
                message = f"Procurement Request for {self.name} is submitted"
                for user in ceo:
                    self.send_notification(message, user, title, model = self._name, res_id = self.id)
            else:
                record.state = 'processing'
                # for notification
                ceo = self.env.ref("purchase.group_dceo").users
                title = "Procurement Request Submitted"
                message = f"Procurement Request for {self.name} is submitted"
                for user in ceo:
                    self.send_notification(message, user, title, model = self._name, res_id = self.id)


    
    def action_by_dceo_request_approval(self):
        """
        This method handles the approval of a procurement request by the CEO,
        deducting quantities from the associated procurement plan's quarters
        and sending notifications to the employee.
        """
        for record in self:
            # Update the state to 'approved'
            record.state = 'dceo_approved'
            record.dceo_name = self.env.user

            # Send notification to the employee
            title = "Procurement request is Approved by DCEO"
            message = f"Procurement request {record.name} is Approved By DCEO"
            ceo = self.env.ref("purchase.group_ceo").users
            for user in ceo:
                record.send_notification(message=message, user=user, title=title, model=record._name, res_id=record.id)
            self.env.user.notify_success(title=title, message=message)



    def action_by_ceo_request_approval(self):
        """
        This method handles the approval of a procurement request by the CEO,
        deducting quantities from the associated procurement plan's quarters
        and sending notifications to the employee.
        """
        for record in self:
            # Update the state to 'approved'
            record.state = 'approved'
            record.ceo_name = self.env.user

            # Send notification to the employee
            title = "Procurement request is Approved"
            message = f"Procurement request {record.name} is Approved By CEO"
            user = record.create_uid
            record.send_notification(message=message, user=user, title=title, model=record._name, res_id=record.id)
            purchase_manager = self.env.ref("purchase.group_purchase_manager").users
            for user in purchase_manager:
                record.send_notification(message=message, user=user, title=title, model=record._name, res_id=record.id)
            # Notify the user
            self.env.user.notify_success(title=title, message=message)



    # def action_by_ceo_refuse_request(self):
    #     for record in self:
    #         record.state = 'rejected'
            
    #         title = "Procurement Plan is Refused"
    #         message = f"procurement plan for {self.name} is refused"
    #         user = self.create_uid
    #         self.send_notification(message=message, user=user, title=title, model=self._name, res_id=self.id)
    #         self.env.user.notify_success(title=title, message=message) 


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
