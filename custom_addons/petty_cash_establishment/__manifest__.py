{
    'name': 'Petty Cash Establishment',
    'version': '1.0',
    'category': 'Accounting',
    'summary': 'Add approval workflow for petty cash establishment',
    'description': """
    This module adds an approval workflow for petty cash establishment, ensuring validation
    and approvals at different stages before posting.
    """,
    'author': 'Chala Olani',
    'depends': ['account','finance_requests','custom_notification','web_notify'],
    "data": [
        "security/ir.model.access.csv",
        'data/petty_cash_journal_data.xml',
        "views/petty_cash_establisment_views.xml",
        'views/petty_cash_payment_views.xml',
        'views/rejection_wizard.xml',
        "views/menu.xml",
    ],
    'installable': True,
    'application': False,
}
