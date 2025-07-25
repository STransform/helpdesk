{
    'name': 'Discipline Case',
    'version': '1.0',
    'category': 'Human Resources',
    'author': 'Simon Temesten',
    'website': 'OTech',
    'depends': ['base', 'hr','mail','user_group','custom_notification',],  # Dependencies on base and hr modules
    'data': [
        # 'security/record_rule.xml',
        'security/ir.model.access.csv',
        'data/discipline_case_data.xml',
        'views/discipline_case_views.xml',
        'views/menu.xml',
        "report/report.xml",  
        "report/template.xml",
    ],
    'installable': True,
    'application': True,
}
