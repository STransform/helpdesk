{
    'name': "Recruitment Request", 
    'version':'1.0.0', 
    'category': 'Human Resources', 
    'author': "Simon & Yohanes",
    'depends' : ['hr', 'base', 'web','mail', 'hr_recruitment','user_group','custom_notification','attachment_public_override' ], 
    'installable': True, 
    'data': [
        "security/ir.model.access.csv",
        "wizard/recruitment_approval_wizard.xml",
        "views/recruitment_request_view.xml",
        "views/menu.xml",
        "report/recruitment_report.xml",
        "report/recruitment_template.xml",

        # "security/groups.xml",
    ]
}