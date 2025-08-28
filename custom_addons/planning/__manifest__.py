{
    'name': 'Planning Module',
    'version': '1.0',
    'summary': 'Planning Module for HR Recruitment and Procurement',
    'category': 'Human Resources',
    'author': 'Chala Olani',
    'depends': ['base', 'hr','user_group', 'custom_notification','product','web_notify'],
    'data': [
        'security/ir.model.access.csv',
        'views/need_assessment_views.xml',
        'views/training_term_view.xml',
        'views/strategic_plan_view.xml',
        'views/hr_quarter_plan_view.xml',
        'views/menu.xml',
        'data/term_of_training_data.xml',
    ],
    'installable': True,
    'application': True,
}
