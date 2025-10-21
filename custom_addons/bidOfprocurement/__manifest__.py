{
    'name': 'Bid Evaluation and Procurement',
    'version': '18.0.1.0.0',
    'category': 'Purchase',
    'summary': 'Enhanced Purchase Order and Requisition Features',
    'description': """
        Custom enhancements for purchase orders and requisitions
        including automatic quantity fetching and validation.
    """,
    'author': 'Your Company',
    'website': 'https://github.com/nigus1bekele',
    'depends': ['base', 'purchase', 'purchase_requisition'],
    'data': [
        'views/purchase_requistion_views.xml',
        'views/purchase_order_views.xml',
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
}