{
    'name': "Employee Promotion",
    'version': '18.0.1.0.0',
    'category': 'Human Resources',
    'summary': ' This module helps to manage the proper employee promotion '
               'process.',
    'description': 'With the help of this module you can set promotion for'
                   'employee. Also, the promotion is visible on each employee '
                   'form.',
    'author': 'Yohanes Mesfin',
    'maintainer': 'Yohanes Mesfin',
    'website': 'https://www.github.com/johnnas12',
    'depends': ['mail', 'hr_contract', 'hr_recruitment_request'],
    'data': [
        'security/ir.model.access.csv',
        'data/cron_job.xml',
        'views/employee_promotion_views.xml',
        'views/promotion_type_views.xml',
        'views/hr_employee_views.xml',
        'views/approved_promotion.xml',
        'views/applications.xml',
        'views/vacancy.xml',
        'views/short_listed.xml',
        'views/ceo_approved.xml',
        'report/employee_promotion_report.xml',
        'report/employee_promotion_templates.xml',
        
    ],
    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}
