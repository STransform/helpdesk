# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class BidEvaluation(models.Model):
    _name = 'bid.evaluation'
    _description = 'Bid/Quotation Evaluation'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="Title")
    requisition_id = fields.Many2one('purchase.requisition', string="Purchase Requisition")
    purchase_order_id = fields.Many2one('purchase.order', 'RFQ')
    partner_id = fields.Many2one('res.partner',  string="Vendor")
    date = fields.Date(string="Date", default = lambda self: fields.Date.today())
    evaluation_guidelines = fields.Text('Evaluation Guidelines', readonly=True)
    score_limit = fields.Integer('Highest Score')
    score_avg = fields.Float('Average Score', compute="_compute_score_avg")
    score_finance_avg = fields.Float('Average Score', compute="_compute_score_financial_avg")
    notes = fields.Text('Notes')


    financial_weight = fields.Float(string="Financial Weight", default=70.0)  # Percentage weight for financial
    technical_weight = fields.Float(string="Technical Weight", default=30.0)  # Percentage weight for technical

    
    total_percentage = fields.Float(string="Total Percentage", compute="_compute_total_percentage", store=True)



    checklist_item_ids = fields.One2many('bid.evaluation.checklist','bid_evaluation_id', string="Evaluation Checklist")
    question_ids = fields.One2many('bid.evaluation.question', 'bid_evaluation_id', string="Bid Evaluation Questions")
    financial_question_ids = fields.One2many('bid.evaluation.financial.question', 'bid_evaluation_id', string="Bid Evaluation Questions")
    attachment_ids = fields.Many2many(
        'ir.attachment', string='Attachments',
        help="Attach documents related to this training session.",
        
    )




    selection_justification = fields.Text('Selection Justification')
    # bid_approver_ids = fields.Many2many('bid.panel.members', string="Panel Members")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('preliminary', 'Preliminary'),
        ('technical', 'Technical'),
        ('financial', 'Financial'),
        ('to_approve', 'To Approve'),
        ('failed', 'Failed'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
        ], default='draft', string="Status", tracking=True)
    user_id = fields.Many2one('res.users', string="Evaluation By", default=lambda self: self.env.user, tracking=True)
    signature = fields.Binary(string="Signature", attachment=True)
    signed_by = fields.Many2one('res.users', string="Signed By")
    signed_date = fields.Date('Signed Date')

    signature_endo2 = fields.Binary(string="Signature", attachment=True)
    signed_by_endo2 = fields.Many2one('res.users', string="Signed By")
    signed_date_endo2 = fields.Date('Signed Date')

    signature_endo3 = fields.Binary(string="Signature", attachment=True)
    signed_by_endo3 = fields.Many2one('res.users', string="Signed By")
    signed_date_endo3 = fields.Date('Signed Date')


    signature1 = fields.Binary(string="Signature", attachment=True,)
    signed_by1 = fields.Many2one('res.users', string="Signed By", placeholder="Signed By")
    signed_date1 = fields.Date('Signed Date', placeholder="Signed Date")

    signature2 = fields.Binary(string="Signature", attachment=True)
    signed_by2 = fields.Many2one('res.users', string="Signed By", placeholder="Signed By")
    signed_date2 = fields.Date('Signed Date', placeholder="Signed Date")

    signature3 = fields.Binary(string="Signature", attachment=True)
    signed_by3 = fields.Many2one('res.users', string="Signed By", placeholder="Signed By")
    signed_date3 = fields.Date('Signed Date', placeholder="Signed Date")


    signature4 = fields.Binary(string="Signature", attachment=True,)
    signed_by4 = fields.Many2one('res.users', string="Signed By", placeholder="Signed By")
    signed_date4 = fields.Date('Signed Date', placeholder="Signed Date")

    signature5 = fields.Binary(string="Signature", attachment=True)
    signed_by5 = fields.Many2one('res.users', string="Signed By", placeholder="Signed By")
    signed_date5 = fields.Date('Signed Date', placeholder="Signed Date")

    signature6 = fields.Binary(string="Signature", attachment=True)
    signed_by6 = fields.Many2one('res.users', string="Signed By", placeholder="Signed By")
    signed_date6 = fields.Date('Signed Date', placeholder="Signed Date")




    @api.model
    def save_signature_attachment(self):
        """Ensure the signature is saved as an attachment so it can be referenced in the report."""
        for record in self:
            if record.signature:
                attachment = self.env['ir.attachment'].search([
                    ('res_model', '=', 'bid.evaluation'),
                    ('res_id', '=', record.id),
                    ('res_field', '=', 'signature')
                ], limit=1)
                if not attachment:
                    self.env['ir.attachment'].create({
                        'name': f'signature_{record.id}.png',
                        'type': 'binary',
                        'datas': record.signature,
                        'res_model': 'bid.evaluation',
                        'res_id': record.id,
                        'res_field': 'signature',
                        'mimetype': 'image/png'
                    })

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

 

    def cancel_evaluation(self):
        self.write({'state': 'cancel'})

    def reset_to_draft(self):
        self.write({'state': 'draft'})
            
    def approve_evaluation(self):
        # check if total of question_ids.score is greater than 0:
        total_score = sum([question.score for question in self.question_ids])
        if total_score == 0:
            raise UserError(_('Please make sure that all evaluation criteria are scored properly and try again.'))
        else:
            self.write({'state': 'done'})


    def preliminary_evaluation(self):
        self.write({'state': 'preliminary'})

        # for notification
        technical_team = self.env.ref("purchase.group_technical_team").users
        title = "Preliminary Evaluation is Done" 
        message = f"Preliminary Evaluation for {self.name} is done proceed to technical evaluation"
        for user in technical_team:
            self.send_notification(message, user, title, model = self._name, res_id = self.id)

    def preliminary_evaluation_failed(self):
        self.write({'state': 'failed'})

        # for notification
        technical_team = self.env.ref("purchase.group_technical_team").users
        title = "Preliminary Evaluation Failed" 
        message = f"Preliminary Evaluation for {self.name} is failed"
        for user in technical_team:
            self.send_notification(message, user, title, model = self._name, res_id = self.id)



    def technical_evaluation(self):
        self.write({'state': 'technical'})

        # for notification
        technical_team = self.env.ref("purchase.group_financial_team").users
        title = "Technical Evaluation is Done"
        message = f"Technical Evaluation for {self.name} is done proceed to financial evaluation"
        for user in technical_team:
            self.send_notification(message, user, title, model = self._name, res_id = self.id)


    def financial_evaluation(self):
        self.write({'state': 'financial'})

        # for notification
        technical_team = self.env.ref("purchase.group_approver_team").users
        title = "Financial Evaluation is Done"
        message = f"Financial Evaluation for {self.name} is done proceed to approval"
        for user in technical_team:
            self.send_notification(message, user, title, model = self._name, res_id = self.id)


    @api.constrains('question_ids')
    def _check_technical_question_scores(self):
        for rec in self:
            for question in rec.question_ids:
                if question.score > question.weight:
                    raise ValidationError(
                        _("The score for '%s' (%s) cannot exceed its weight (%s).") % 
                        (question.name, question.score, question.weight)
                    )

    @api.constrains('financial_question_ids')
    def _check_financial_question_scores(self):
        for rec in self:
            for question in rec.financial_question_ids:
                if question.score > question.weight:
                    raise ValidationError(
                        _("The score for '%s' (%s) cannot exceed its weight (%s).") % 
                        (question.name, question.score, question.weight)
                    )

    # @api.depends('financial_question_ids.score')
    # def _compute_score_financial_avg(self):
    #     for rec in self:
    #         scores = rec.financial_question_ids.mapped('score')
    #         if len(scores) != 0:
    #             rec.score_finance_avg = sum(scores) / len(scores)
    #         else:
    #             rec.score_finance_avg = 0

    @api.depends('financial_question_ids.score', 'financial_question_ids.weight')
    def _compute_score_financial_avg(self):
        for rec in self:
            weighted_percentages = []
            
            for question in rec.financial_question_ids:
                if question.weight > 0: 
                    percentage = (question.score / question.weight) * 100
                    weighted_percentages.append(percentage)
            
            if len(weighted_percentages) > 0:
                rec.score_finance_avg = sum(weighted_percentages) / len(weighted_percentages)
            else:
                rec.score_finance_avg = 0


    
    @api.depends('question_ids.score', 'question_ids.weight')
    def _compute_score_avg(self):
        for rec in self:
            weighted_percentages = []
            
            for question in rec.question_ids:
                if question.weight > 0: 
                    percentage = (question.score / question.weight) * 100
                    weighted_percentages.append(percentage)
            
            if len(weighted_percentages) > 0:
                rec.score_avg = sum(weighted_percentages) / len(weighted_percentages)
            else:
                rec.score_avg = 0


    @api.depends('score_avg', 'score_finance_avg', 'financial_weight', 'technical_weight')
    def _compute_total_percentage(self):
        for rec in self:
            rec.total_percentage = (rec.score_avg * (rec.technical_weight / 100)) + \
                                   (rec.score_finance_avg * (rec.financial_weight / 100))


    @api.constrains('financial_weight', 'technical_weight')
    def _check_weight_limit(self):
        for rec in self:
            # Ensure that the sum of financial and technical weights does not exceed 100
            total_weight = rec.financial_weight + rec.technical_weight
            if total_weight > 100:
                raise ValidationError(
                    _("The sum of financial weight (%d) and technical weight (%d) exceeds 100.") %
                    (rec.financial_weight, rec.technical_weight)
                )


    
    def unlink(self):
        if self.state != 'draft':
            raise UserError(
                        'You can only delete bid evaluation records that are in a draft state.'
                    )
        else:
            if self.purchase_order_id:
                self.purchase_order_id.write({
                    'has_evaluation': False,
                })
        return super(BidEvaluation, self).unlink()
    
 
class BidEvaluationQuestion(models.Model):
    _name = 'bid.evaluation.question'
    _description = 'Bid Evaluation Question'

    name = fields.Char(string="Question / Factor")
    weight = fields.Float(string="Weight")
    score = fields.Integer('Score')
    remarks = fields.Text('Remarks')
    bid_evaluation_id = fields.Many2one('bid.evaluation', string="Bid Evaluation")



    
    @api.constrains('score')
    def _check_max_score(self):
        if self.bid_evaluation_id.score_limit:
            if self.score > self.bid_evaluation_id.score_limit:
                raise ValidationError(
                    _(f"The maximum score limit you can provide on each question/factor is {self.bid_evaluation_id.score_limit}."))

class BidEvaluationChecklist(models.Model):
    _name = 'bid.evaluation.checklist'
    _description = 'Bid Evaluation Checklist'

    name = fields.Char(string="Item")
    item_clear = fields.Selection([
        ('yes', 'Yes'),
        ('no', 'No'),
        ], string="Available", required=True)
    bid_evaluation_id = fields.Many2one('bid.evaluation', string="Bid Evaluation")


class BidEvaluationFinancialQuestion(models.Model):
    _name = 'bid.evaluation.financial.question'
    _description = 'Bid Evaluation Question'

    name = fields.Char(string="Question / Factor")
    weight = fields.Float(string="Weight")
    score = fields.Integer('Score')
    remarks = fields.Text('Remarks')
    bid_evaluation_id = fields.Many2one('bid.evaluation', string="Bid Evaluation")
    signature = fields.Binary(string="Signature", attachment=True)
    signed_by = fields.Many2one('res.users', string="Signed By")
    signed_date = fields.Date('Signed Date')





    # @api.constrains('score')
    # def _check_max_score(self):
    #     if self.bid_evaluation_id.score_limit:
    #         if self.score > self.bid_evaluation_id.score_limit:
    #             raise ValidationError(
    #                 _(f"The maximum score limit you can provide on each question/factor is {self.bid_evaluation_id.score_limit}."))
