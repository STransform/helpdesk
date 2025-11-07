{
    'name': 'Performance Evaluation',
    'version': '1.0',
    'category': 'Human Resources',
    'summary': 'Employee Performance Evaluation for OTech',
    'description': """
        Employee performance evaluation module with task-based (70%) and characteristics-based (30%) assessments,
        configurable criteria, approval workflow, and integration with payroll for bonuses/increments.
    """,
    'depends': ['base', 'hr', 'mail', 'user_group'],
    'data': [
        'security/ir.model.access.csv',
        'data/performance_type_data.xml',
        'data/evaluation_config_data.xml',
        # 'data/cron_data.xml',
        'views/performance_type_config_views.xml',
        'views/evaluation_views.xml',
        # 'views/config_views.xml',
        'wizards/wizard.xml',
        'views/cumulative_summary_view.xml',
        'reports/report.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
