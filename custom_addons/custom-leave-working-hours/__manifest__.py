# -*- coding: utf-8 -*-
{
    'name': "custom-leave-working-hours",

    'summary': "Custom Leave Working Hours",

    'description': """
        Long description of module's purpose
    """,

    'author': "Yohanes Mesfin",
    'website': "https://github.com/johnnas12",

    'category': 'Uncategorized',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['base', 'hr', 'hr_holidays', 'resource'],

    # always loaded
    'data': [
        # 'security/ir.model.access.csv',
        'views/hr_leave_type_views.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}

