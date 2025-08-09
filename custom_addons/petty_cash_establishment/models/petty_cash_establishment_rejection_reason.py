from odoo import api,fields,models
from odoo.exceptions import UserError

class PettyCashEstablishmentRejectionReasonWizard(models.TransientModel):
    _name = "petty.cash.establishment.rejection.reason.wizard"
    _description = "Rejection Reason Wizard"

    rejection_reason = fields.Text(string="Rejection Reason", required=True)
    
    def confirm_rejection(self):
        active_id = self.env.context.get('active_id')
        if not active_id:
            raise UserError("No active record found.")
        
        establishment = self.env['petty.cash.establishment'].browse(active_id)
        if not establishment:
            raise UserError("Petty Cash Establishment not found.")
        if not self.rejection_reason:
            raise UserError("Please provide a rejection reason.")
        
        establishment.write({'state': 'rejected', 'rejection_reason': self.rejection_reason})
        message = f"Petty cash establishment request for {establishment.paid_to_employee.name} has been rejected"
        title = "Petty Cash Establishment"

        self.env.user.notify_warning(message="Request Rejected successfully", title="Success")
        establishment.prepared_by.notify_warning(message=message, title=title)
        establishment.send_notification(message=message, user=establishment.prepared_by, title=title, model=establishment._name, res_id=establishment.id)




class PettyCashPaymentRejectionReasonWizard(models.TransientModel):
    _name = "petty.cash.payment.rejection.reason.wizard"
    _description = "Rejection Reason Wizard"

    rejection_reason = fields.Text(string="Rejection Reason", required=True)

    def confirm_rejection(self):
        active_id = self.env.context.get('active_id')
        if not active_id:
            raise UserError("No active record found.")

        payment = self.env['petty.cash.payment'].browse(active_id)
        if not payment:
            raise UserError("Petty Cash Payment not found.")
        if not self.rejection_reason:
            raise UserError("Please provide a rejection reason.")

        payment.write({'state': 'rejected', 'rejection_reason': self.rejection_reason})
        message = f"Petty cash payment request for {payment.paid_to_employee.name} has been rejected"
        title = "Petty Cash Payment"

        self.env.user.notify_warning(message="Request Rejected successfully", title="Success")
        payment.prepared_by.notify_warning(message=message, title=title)
        payment.send_notification(message=message, user=payment.prepared_by, title=title, model=payment._name, res_id=payment.id)

        
    