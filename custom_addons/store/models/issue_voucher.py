from odoo import models, fields, api, _
from odoo.exceptions import UserError

class GoodIssueVoucher(models.Model):
    _name = 'good.issue.voucher.cost'
    _description = 'Good Issue Voucher'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Voucher Number', required=True, copy=False, readonly=True, tracking=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, readonly=True, tracking=True)
    department_id = fields.Many2one('hr.department', string='Department', readonly=True, tracking=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', readonly=True, tracking=True)
    checker_id = fields.Many2one('hr.employee', string='Checker', readonly=True, tracking=True)
    store_keeper_id = fields.Many2one('hr.employee', string='Store Keeper', readonly=True, tracking=True)
    checker_approved_date = fields.Datetime(string='Checker Approved Date', readonly=True, tracking=True)
    store_approved_date = fields.Datetime(string='Store Approved Date', readonly=True, tracking=True)
    received_date = fields.Datetime(string='Received Date', readonly=True, tracking=True)
    reason = fields.Text(string='Reason', readonly=True, tracking=True)
    issue_voucher_cost_line_ids = fields.One2many('good.issue.voucher.cost.line', 'voucher_id', readonly=True, string='Issue Voucher Lines')
    requisition_id = fields.Many2one('store.requisition', string='Store Requisition', readonly=True)
    journal_entry_id = fields.Many2one('account.move', string='Journal Entry', readonly=True, tracking=True)
    journal_template_line_ids = fields.One2many('good.issue.voucher.journal.line', 'voucher_id', string='Journal Template Lines')
    is_editable = fields.Boolean(string='Is Editable', default=True, compute='_compute_is_editable', store=False)
    create_date = fields.Datetime(string='Creation Date', default=fields.Datetime.now, readonly=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, readonly=True)

    @api.depends('journal_entry_id')
    def _compute_is_editable(self):
        for record in self:
            record.is_editable = not bool(record.journal_entry_id)

    def send_notification(self, message, user, title, model, res_id):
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
            'action_model': model,
            'action_res_id': res_id
        })

    @api.model_create_multi
    def create(self, vals_list):
        records = super(GoodIssueVoucher, self).create(vals_list)
        for record in records:
            title = "Good Issue Voucher Created"
            message = f"Good Issue Voucher {record.name} has been created. Please review and post it."
            cost_accountants = self.env.ref('store.group_cost_Accountant').users
            for user in cost_accountants:
                record.send_notification(message, user, title, 'good.issue.voucher.cost', record.id)
        return records
    
    def post_journal_entries(self):
        self.ensure_one()
        if self.journal_entry_id:
            raise UserError(_("A journal entry has already been posted for this Good Issue Voucher."))
        
        if not self.journal_template_line_ids:
            raise UserError(_("No journal template lines found. Please generate the journal template first."))

        if not self.env.user.has_group('store.group_cost_Accountant'):
            raise UserError(_("You do not have the required permissions to post journal entries."))

        # Validate debit and credit balance
        total_debit = sum(line.debit for line in self.journal_template_line_ids)
        total_credit = sum(line.credit for line in self.journal_template_line_ids)
        if abs(total_debit - total_credit) > 0.01:  # Allow small rounding differences
            raise UserError(_("Debit and Credit amounts must balance. Debit: %s, Credit: %s" % (total_debit, total_credit)))

        # Get the journal
        journal = self.env.ref('cost_of_accounting.journal_grn_materials')
        if not journal:
            raise UserError(_("No journal found. Please configure a journal in the accounting settings."))

        # Create journal entry
        move_vals = {
            'journal_id': journal.id,
            'date': fields.Date.today(),
            'ref': f"GIV {self.name}",
            'line_ids': [(0, 0, {
                'account_id': line.account_id.id,
                'name': line.name,
                'debit': line.debit,
                'credit': line.credit,
                'product_id': line.product_id.id,
                'quantity': line.quantity,
            }) for line in self.journal_template_line_ids]
        }

        # Create and post the journal entry
        journal_entry = self.env['account.move'].create(move_vals)
        journal_entry.action_post()

        # Link the journal entry to the voucher
        self.journal_entry_id = journal_entry.id

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': journal_entry.id,
            'view_mode': 'form',
            'target': 'current',
        }
        
    def generate_journal_template(self):
        self.ensure_one()
        if self.journal_entry_id:
            raise UserError(_("Journal Entry already exists for this Good Issue Voucher"))

        if not self.env.user.has_group('store.group_cost_Accountant'):
            raise UserError(_("You do not have the required permissions to generate journal templates."))

        self.journal_template_line_ids.unlink()  # Clear existing lines

        for line in self.issue_voucher_cost_line_ids:
            if not line.product_id:
                continue

            # Get accounts from product configuration
            debit_account = line.product_id.product_tmpl_id.cost_of_goods_sold_account_id
            credit_account = line.product_id.product_tmpl_id.inventory_account_id

            if not debit_account:
                raise UserError(_("Cost of Goods Sold account is not set for product: %s" % line.product_id.name))
            if not credit_account:
                raise UserError(_("Inventory account is not set for product: %s" % line.product_id.name))

            amount = line.total_cost

            # Create debit line
            self.journal_template_line_ids.create({
                'voucher_id': self.id,
                'account_id': debit_account.id,
                'name': f'Debit for {line.product_id.name}',
                'debit': amount,
                'credit': 0.0,
                'product_id': line.product_id.id,
                'quantity': line.product_qty
            })

            # Create credit line
            self.journal_template_line_ids.create({
                'voucher_id': self.id,
                'account_id': credit_account.id,
                'name': f'Credit for {line.product_id.name}',
                'debit': 0.0,
                'credit': amount,
                'product_id': line.product_id.id,
                'quantity': line.product_qty
            })


class GoodIssueVoucherLine(models.Model):
    _name = 'good.issue.voucher.cost.line'
    _description = 'Good Issue Voucher Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    voucher_id = fields.Many2one('good.issue.voucher.cost', string='Voucher', required=True,readonly=True, ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Product', required=True, readonly=True, tracking=True)
    product_qty = fields.Float(string='Quantity', required=True,readonly=True, tracking=True)
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measurements', readonly=True, related='product_id.uom_id')
    unit_cost = fields.Float(string='Unit Cost', required=True,readonly=True, tracking=True)
    total_cost = fields.Float(string='Total Cost', compute='_compute_total_cost', store=True,readonly=True)
    serial_no = fields.Char(string='Serial Numbers', readonly=True, tracking=True)
    remark = fields.Text(string='Remarks')

    @api.depends('product_qty', 'unit_cost')
    def _compute_total_cost(self):
        for line in self:
            if line.product_qty <= 0:
                raise UserError(_(f"Product quantity for {line.product_id.name} must be greater than zero."))
            if line.unit_cost <= 0:
                raise UserError(_(f"Unit cost for {line.product_id.name} must be greater than zero."))
            line.total_cost = line.product_qty * line.unit_cost

class GoodIssueVoucherJournalLine(models.Model):
    _name = 'good.issue.voucher.journal.line'
    _description = 'Journal Template Line for Good Issue Voucher'

    voucher_id = fields.Many2one('good.issue.voucher.cost', string='Good Issue Voucher', ondelete='cascade')
    account_id = fields.Many2one('account.account', string='Account', required=True)
    name = fields.Char(string='Label')
    debit = fields.Float(string='Debit')
    credit = fields.Float(string='Credit')
    product_id = fields.Many2one('product.product', string='Product')
    quantity = fields.Float(string='Quantity')