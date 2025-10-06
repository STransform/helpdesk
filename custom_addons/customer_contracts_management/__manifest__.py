{
    'name': 'Customer Contracts Management',
    'version': '18.0.1.0.0',
    'category': 'Sales',
    'summary': 'Simplify and Manage Customer Contracts',
    'description': """
        Manage flexible contracts effortlessly:
        - Create and manage contracts
        - Send emails and generate invoices
        - Automated stage updates (Expired Soon/Expired)
        - Renew contracts with parent linking
        - Configure plans, types, tags, stages
        - PDF reports and multi-view support
    """,
    'author': 'Your Name (inspired by Probuse Consulting)',
    'website': 'http://www.yourwebsite.com',
    'depends': ['account', 'sale', 'mail', 'custom_notification', 'web_notify'],
    'data': [
        'security/ir.model.access.csv',
        'data/contract_data.xml',
        'views/contract_views.xml',
        'views/sub_contract_views.xml',
        # 'views/contract_stage_views.xml',
        # 'views/contract_plan_views.xml',
        'views/contract_type_views.xml',
        'views/contract_tag_views.xml',
        'wizards/contract_renew_wizard.xml',  # Add wizard views here if needed
        'report/contract_report.xml',
        'report/contract_report_template.xml',
        'data/cron.xml',
        'data/sequence.xml',
        'views/sale_order_view.xml',
        'wizards/wizard_reject_contract_view.xml',
        'wizards/wizard_approve_contract_view.xml',
    ],
    'demo': [],  # Add demo data if needed
    'installable': True,
    'auto_install': False,
    'application': True,
    'license': 'OPL-1',
}