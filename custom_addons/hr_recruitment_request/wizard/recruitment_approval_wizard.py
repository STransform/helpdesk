from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import timedelta
import logging

_logger = logging.getLogger(__name__)

class RecruitmentApprovalWizard(models.TransientModel):
    _name = 'recruitment.approval.wizard'
    _description = 'Recruitment Approval Wizard'

    is_hr_director = fields.Boolean(default=False)
    recruitment_type = fields.Selection([
        ('promotion', 'Promotion'),
        ('transfer', 'Transfer'),
        ('external', 'External'),
    ], string='Recruitment Type')
    comment = fields.Text(string='Comment')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        approver = self.env.context.get('approver')
        _logger.info(f"Approval Wizard Context: {self.env.context}")
        res['is_hr_director'] = approver == 'hr_director'
        return res

    def action_confirm(self):
        request_ids = self.env.context.get('active_ids', [self.env.context.get('active_id')])
        requests = self.env['hr.recruitments'].browse(request_ids)
        if not requests:
            raise ValidationError(_("Request not found."))

        approver = self.env.context.get('approver')
        for wizard in self:
            if approver == 'hr_director' and not wizard.recruitment_type:
                raise ValidationError(_("Recruitment type is required for HR Director approval."))
            for record in requests:
                vals = {}
                if approver == 'hr_director':
                    vals.update({
                        'state_by_hr_director': 'approved',
                        'recruitment_type': wizard.recruitment_type,
                        'comment_by_hr_director': wizard.comment,
                    })
                    # dceo = self.env.ref("user_group.group_admin_dceo").users
                    # title = "Recruitment Request Approved"
                    # message = f"Recruitment Request has been approved by the HR Director."
                    # for user in dceo:
                    #     record.send_notification(message, user, title, model=record._name, res_id=record.id)
                    #     user.notify_success(title=title, message=message)
                elif approver == 'dceo':
                    vals.update({
                        'state_by_dceo': 'approved',
                        'comment_by_dceo': wizard.comment,
                    })
                    # ceo = self.env.ref("user_group.group_ceo").users
                    # title = "Recruitment Request Approved"
                    # message = f"Recruitment Request has been approved by the DCEO."
                    # for user in ceo:
                    #     record.send_notification(message, user, title, model=record._name, res_id=record.id)
                    #     user.notify_success(title=title, message=message)
                elif approver == 'ceo':
                    if record.duration <= 0:
                        raise ValidationError(_("Deadline duration must be greater than zero."))
                    approval_date = fields.Datetime.now()
                    deadline_date = (approval_date + timedelta(days=record.duration)).date()
                    vals.update({
                        'state_by_ceo': 'approved',
                        'comment_by_ceo': wizard.comment,
                        'ceo_approved_date': approval_date,
                        'deadline': deadline_date,
                    })
                    # title = "Recruitment Request Approved"
                    # message = f"Recruitment Request has been approved by the CEO. Deadline set to {deadline_date}."
                    # record.send_notification(message, record.created_by, title, model=record._name, res_id=record.id)
                    # record.created_by.notify_success(title=title, message=message)

                record.write(vals)
                record._compute_combined_state()