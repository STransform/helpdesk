# -*- coding: utf-8 -*-
{
    'name': "attendance-status",

    'summary': "Track attendance status of employees",

    'description': """
            A module to track the status of checkin and checkout and summarize the state if the employee is Early out or Late in
    """,

    'author': "Yohanes Mesfin",
    'website': "https://www.github.com/johnnas12",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/15.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'human resources',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['base', 'hr_attendance'],

    # always loaded
    'data': [
        # 'security/ir.model.access.csv',
        'views/hr_attendance_status_views.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}

