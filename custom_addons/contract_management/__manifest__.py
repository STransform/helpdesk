# -*- coding: utf-8 -*-
{
    'name': "contract_management",

    'summary': "Short (1 phrase/line) summary of the module's purpose",

    'description': """
Long description of module's purpose
    """,

    'author': "Kuma and Sena @otech",
    'website': "otech.et",
    'category': 'Uncategorized',
    'version': '18.0',

    # any module necessary for this one to work correctly
    'depends': ['base', 'mail', 'account', 'project'],

    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'views/contract_view.xml',
        'data/sequence.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}
