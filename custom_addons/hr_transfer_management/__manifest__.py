{
    'name': 'HR Transfer Management',
    'version': '1.0',
    'summary': 'Manage employee transfer requests',
    'description': 'Module to handle employee transfers initiated by employees or departments.',
    'category': 'Human Resources',
    'depends': ['base','hr', 'mail','custom_notification','user_group','attachment_public_override'],
    'data': [
        'security/ir.model.access.csv',
        'security/attachment_rules.xml',
        'views/hr_department_transfer_views.xml',
        'views/hr_employee_transfer_views.xml',
        'views/reject_reason_wizard_views.xml',
        'data/sequence_data.xml',
        'views/menu_item_view.xml',
    ],
    'installable': True,
    'application': True,
}