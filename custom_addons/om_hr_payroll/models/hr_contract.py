# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class HrContract(models.Model):
    """
    Employee contract based on the visa, work permits
    allows to configure different Salary structure
    """
    _inherit = 'hr.contract'
    _description = 'Employee Contract'

    struct_id = fields.Many2one('hr.payroll.structure', string='Salary Structure')
    schedule_pay = fields.Selection([
        ('monthly', 'Monthly'),
        ('quarterly', 'Quarterly'),
        ('semi-annually', 'Semi-annually'),
        ('annually', 'Annually'),
        ('weekly', 'Weekly'),
        ('bi-weekly', 'Bi-weekly'),
        ('bi-monthly', 'Bi-monthly'),
    ], string='Scheduled Pay', index=True, default='monthly',
    help="Defines the frequency of the wage payment.")
    resource_calendar_id = fields.Many2one(required=True, help="Employee's working schedule.")
    house_allowance = fields.Monetary(string="House Allowance", help="House allowance.")
    transport_allowance = fields.Monetary(
        string="Transport Allowance", help="Transport allowance"
    )
    hardship_allowance = fields.Monetary(
        string="Hardship Allowance", help="Hardship Allowance"
    )
    responsibility_allowance = fields.Monetary(
        string="Responsibility Allowance", help="Responsibility Allowance"
    )
    mobile_allowance = fields.Monetary(
        string="Mobile Allowance", help="Mobile allowance"
    )
    feul_allowance = fields.Monetary(string="Feul Allowance", help="Feul allowance")
    tax_exmpted = fields.Monetary(string="Tax Exmpted", help="Tax Exmpted")
    other_allowance = fields.Monetary(string="Other Allowance", help="Other allowances")

    other_allowance = fields.Monetary(string="Other Allowance", help="Other allowances")
    type_id = fields.Many2one('hr.contract.type', string="Employee Category",
                              required=True, help="Employee category",
                              default=lambda self: self.env['hr.contract.type'].search([], limit=1))

    

    def get_all_structures(self):
        """
        @return: the structures linked to the given contracts, ordered by hierachy (parent=False first,
                 then first level children and so on) and without duplicata
        """
        structures = self.mapped('struct_id')
        if not structures:
            return []
        # YTI TODO return browse records
        return list(set(structures._get_parent_structure().ids))

    def get_attribute(self, code, attribute):
        return self.env['hr.contract.advantage.template'].search([('code', '=', code)], limit=1)[attribute]

    def set_attribute_value(self, code, active):
        for contract in self:
            if active:
                value = self.env['hr.contract.advantage.template'].search([('code', '=', code)], limit=1).default_value
                contract[code] = value
            else:
                contract[code] = 0.0


    # for deduction
    busa_gonofa = fields.Boolean(string="Busa Gonofa", help="Busa Gonofa", tracking=True,)
    pp_membership = fields.Boolean(string="PP Membership", help="PP Membership", tracking=True,)
    credit_association = fields.Boolean(string="Credit Association", help="Credit Association", tracking=True,)
    is_management = fields.Boolean(string="Is Management", help="Management Membership", tracking=True,)
    cost_sharing_amount = fields.Monetary(
        string="Cost Sharing Amount",
        help="Enter the fixed cost sharing amount if 'Fixed' type is selected.",
        tracking=True,
    )
    cost_share_start_date = fields.Date(
        string="Cost Sharing Deduction Start Date",
        help="Specify the date when Cost Sharing deductions should start.",
    )
    
    cost_share_end_date = fields.Date(
        string="Cost Sharing Deduction End Date",
        help="Specify the date when Cost Sharing deductions should start.",
    )
    # Loan Deduction Fields
    loan_amount = fields.Float(
        string="Total Loan Amount", help="Enter the total loan amount to be deducted.",
        tracking=True,
    )

    loan_months = fields.Integer(
        string="Number of Deduction Months",
        help="Specify over how many months the loan should be deducted.",
        tracking=True,
    )

    loan_monthly_deduction = fields.Float(
        string="Monthly Loan Deduction",
        compute="_compute_loan_monthly_deduction",
        store=True,
        help="Monthly deduction calculated based on the total loan amount and deduction period.",
    )

    loan_start_date = fields.Date(
        string="Loan Deduction Start Date",
        help="Specify the date when loan deductions should start.",
    )

    loan_end_date = fields.Date(
        string="Loan Deduction End Date",
        compute="_compute_loan_end_date",
        store=True,
        help="Automatically calculated based on the start date and number of months.",
    )

    @api.depends("loan_amount", "loan_months")
    def _compute_loan_monthly_deduction(self):
        for record in self:
            if record.loan_amount and record.loan_months > 0:
                record.loan_monthly_deduction = record.loan_amount / record.loan_months
            else:
                record.loan_monthly_deduction = 0.0

    @api.depends("loan_start_date", "loan_months")
    def _compute_loan_end_date(self):
        for record in self:
            if record.loan_start_date and record.loan_months > 0:
                record.loan_end_date = fields.Date.add(
                    record.loan_start_date, months=record.loan_months
                )
            else:
                record.loan_end_date = False



class HrContractAdvantageTemplate(models.Model):
    _name = 'hr.contract.advantage.template'
    _description = "Employee's Advantage on Contract"

    name = fields.Char('Name', required=True)
    code = fields.Char('Code', required=True)
    lower_bound = fields.Float('Lower Bound', help="Lower bound authorized by the employer for this advantage")
    upper_bound = fields.Float('Upper Bound', help="Upper bound authorized by the employer for this advantage")
    default_value = fields.Float('Default value for this advantage')
