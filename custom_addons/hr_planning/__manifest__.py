{
    'name': "OTech Training Need Assessment",
    'version': '1.0',
    'summary': 'Manage Training Need Assessment and HR Training Plans',
    'depends': ['base', 'hr', 'mail','user_group'],
    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/training_need_views.xml',
        'views/training_plan_views.xml',
        'views/training_term_view.xml',
        'views/menu_item_view.xml',
        'data/term_of_training_data.xml',
    ],
    'installable': True,
    'application': True,
}