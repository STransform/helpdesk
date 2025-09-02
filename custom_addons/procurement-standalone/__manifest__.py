# -*- coding: utf-8 -*-
{
    'name': "procurement-standalone",

    'summary': "This is procurement standalone module implementation contains such as plan, purchase requsition",

    'author': "Yohanes Mesfin",
    'website': "github.com/johnnas12",
    'category': 'purchase',
    'version': '0.1',
    'depends': ['base', 'purchase', 'product', 'hr'],

    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'views/procurement_plan.xml',
        'views/procurement_plan_refusal_wizard.xml',
        'views/merged_plan.xml',
        'views/purchase_requsition.xml',
        'views/purchase_requsition_ceo.xml',
        'views/procurement_stages.xml',
        'views/purchase_method_custom.xml',

        'report/purchase_requsition_report.xml',
        'report/purchase_requsition_template.xml',
        'report/purchase_requsition_report _unplanned.xml',
        'report/purchase_requsition_template_unplanned.xml',




        'data/sequence_data.xml',
        'data/purchase_sequence.xml',
    ],
    # only loaded in demonstration mode
    'demo': [
        'demo/demo.xml',
    ],
}

