from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import date
class PurchaseRequisition(models.Model):
    _name = "purchase.requisition.custom"
    _description = "Manage Purchase Requisition"
    _inherit = ["mail.thread"]  # To enable chatter functionality

    name = fields.Char(string="Requisition Reference", default="New", readonly=True, copy=False)
    procurement_demand_id = fields.One2many('procurement.demands', 'requsition_id',  string='Demands')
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
    total_estimated_amount = fields.Monetary(string="Total Estimated Amount", compute="_compute_total_estimated_amount", store=True)
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.company.currency_id.id)
    is_requested_pr = fields.Boolean(string="Is Requested PR?", default=False)
    is_creator = fields.Boolean(string="Is Creator", compute='_compute_is_creator')
    procurement_plan_id = fields.Many2one('procurement.plan.yearly', string="Procurement Plan Reference", compute="_compute_procurement_plan_id", store=True)
    is_technical_dceo = fields.Boolean(string="Is it DCEO of technical Division?", default=False)
    refusal_reason = fields.Text(string="Refusal Reason", readonly=True, track_visibility='onchange')
    dceo_name = fields.Many2one('res.users', string="DCEO Name")
    ceo_name = fields.Many2one('res.users', string="CEO Name")

    @api.depends('department_id')
    def _compute_procurement_plan_id(self):
        """
        Compute the procurement plan based on the current year and department_id.
        """
        for record in self:
            # Get the current year
            current_year = date.today().year

            # Search for the procurement plan matching the current year and department_id
            procurement_plan = self.env['procurement.plan.yearly'].search([
                ('year', '=', current_year),
                ('department_id', '=', record.department_id.id),
                ('state', '=', 'approved')
            
            ], limit=1)

            # If a matching procurement plan is found, set it
            if procurement_plan:
                record.procurement_plan_id = procurement_plan
            else:
                record.procurement_plan_id = False  # Optional: clear if no match found
                
    # there must be procurement_plan_id is there is not raise an error
    @api.constrains('procurement_plan_id')
    def _check_procurement_plan_id(self):
        for record in self:
            if not record.procurement_plan_id:
                raise ValidationError("Plan not found for this year and department or not approved")

    def unlink(self):
        for record in self:
            if record.state not in ['draft', 'rejected']:
                raise ValidationError("You cannot delete a record that in processing and approved state")
        return super(PurchaseRequisition, self).unlink()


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
            if record.is_technical_dceo:
                users = self.env.ref("purchase.group_dceo_technical").users
                title = f"purchase request arrived from {self.requested_by.name}!"
                message = f"Purchase Request {self.name} is submitted"
                for user in users:
                    self.send_notification(message, user, title, model = self._name, res_id = self.id)
            else:
                users = self.env.ref("purchase.group_dceo").users
                title = f"purchase request arrived from {self.requested_by.name}!"
                message = f"Purchase Request {self.name} is submitted"
                for user in users:
                    self.send_notification(message, user, title, model = self._name, res_id = self.id)


    def action_pr_approve(self):
        for record in self:
            record.state = 'pr_approved'


    def action_dceo_approved(self):
        for record in self:
            record.state = 'dceo_approved'
            record.dceo_name = self.env.user

            ceo = self.env.ref("purchase.group_purchase_manager").users
            title = "purchase request arrived!"
            message = f"Purchase Request sent from {self.department_id.name}"
            for user in ceo:
                self.send_notification(message, user, title, model = self._name, res_id = self.id)




    def action_by_ceo_request_approval(self):
        """
        This method handles the approval of a procurement request by the CEO,
        deducting quantities from the associated procurement plan's quarters
        and sending notifications to the employee.
        """
        for record in self:
            # Ensure there's an associated procurement plan
            if not record.procurement_plan_id:
                raise ValidationError(_("No procurement plan is linked to this requisition."))

            # Deduct quantities from the procurement plan
            procurement_plan = record.procurement_plan_id
            quarters = [
                'procurement_plans',
                'procurement_plans_round2',
                'procurement_plans_round3',
                'procurement_plans_round_four',
            ]

            for demand in record.procurement_demand_id:
                remaining_quantity = demand.quantity
                for quarter_field in quarters:
                    if remaining_quantity <= 0:
                        break

                    # Get the lines of the current quarter for the product
                    quarter_lines = procurement_plan[quarter_field].filtered(
                        lambda line: line.product_id == demand.product_id
                    )

                    for line in quarter_lines:
                        if remaining_quantity <= 0:
                            break

                        # Determine the quantity to subtract
                        if line.quantity >= remaining_quantity:
                            line.quantity -= remaining_quantity
                            remaining_quantity = 0
                        else:
                            remaining_quantity -= line.quantity
                            line.quantity = 0

                # If we couldn't deduct the entire quantity, raise an error
                if remaining_quantity > 0:
                    raise ValidationError(_(
                        "Insufficient quantity in the procurement plan for the product '%s'. "
                        "Please adjust the procurement plan or reduce the demand quantity."
                        % demand.product_id.display_name
                    ))

            # Update the state to 'approved'
            record.state = 'approved'
            record.ceo_name = self.env.user

            # Send notification to the employee
            title = "Procurement request is Approved"
            message = f"Procurement request {record.name} is Approved"
            user = record.create_uid

            purchase_managers = self.env.ref("purchase.group_purchase_manager").users

            for user in purchase_managers:
                record.send_notification(message=message, user=user, title=title, model=record._name, res_id=record.id)
            record.send_notification(message=message, user=user, title=title, model=record._name, res_id=record.id)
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