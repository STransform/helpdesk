{
    'name': 'Pay Grade Management',
    'version': '18.0.1.0.0',
    'category': 'Human Resources/Payroll',
    'summary': 'Manage pay grades, increment steps, and contract salary assignments',
    'description': """
Pay Grade Management
===================
This module extends Odoo's HR functionality to manage pay grades and increment steps for employee contracts.
Key features include:
- Define pay grades with base and ceiling salaries
- Configure up to 9 increment steps per pay grade
- Assign pay grades to job positions and contracts
- Automatically compute wages based on base, ceiling, or increment level
- Ensure salary constraints and unique grade/step assignments
    """,
    'author': 'Your Name/Organization',
    'website': 'https://www.otech.et',
    'license': 'LGPL-3',
    'depends': [
        'hr',
        'hr_contract',
        'mail',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/hr_pay_grade_config_data.xml',
        'views/hr_pay_grade_config.xml',
        'views/hr_contract_views.xml',
        'views/hr_pay_grade_views.xml',
        'views/hr_pay_grade_menu_item.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}