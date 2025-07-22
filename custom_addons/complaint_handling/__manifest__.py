{
    'name': 'Complaint Handling Management',
    'version': '18.0.1.0',  # Updated to Odoo 18 format
    'license': 'LGPL-3',    # Added license key
    'summary': 'Manages employee complaints regarding HR or Discipline Committee decisions.',
    'description': """A module for handling employee complaints, enabling escalation to legal service, CEO, and court.""",
    'author': 'Simon Temesgen',
    'depends': ['base', 'hr', 'user_group', 'custom_notification', 'hr_discipline_case2'],  # Added hr_discipline_case2 as a dependency
    'data': [
        # 'security/groups.xml',
        'security/ir.model.access.csv',
        'security/record_rules.xml',
        'views/complaint_views.xml',
        'views/menu.xml',
        'report/report.xml',
        'report/template.xml',
    ],
    'installable': True,
    'application': True,
}