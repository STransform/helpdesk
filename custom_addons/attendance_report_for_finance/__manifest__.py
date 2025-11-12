{
    'name': 'Attendance Report For Finance',
    'version': '1.0',
    'category': 'Custom',
    'summary': 'Custom module for Odoo',
    'sequence': 1,
    'author': 'Your Company',
    'website': 'https://www.yourcompany.com',
    'license': 'LGPL-3',
    'depends': [
        'base','hr','hr_contract'
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/hr_attendance_report_for_finance_view.xml',
        'views/menu_views.xml'
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'assets': {},
    'images': [
        'static/description/icon.png',
    ],
}  