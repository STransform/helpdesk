{
    'name': "OTech Training Need Assessment",
    'version': '1.0',
    'summary': 'Manage Training Need Assessment and HR Training Plans',
    'depends': ['base', 'hr', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/training_need_views.xml',
        'views/training_plan_views.xml',
        'views/menu_item_view.xml'
    ],
    'installable': True,
    'application': True,
}