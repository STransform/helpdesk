{
    'name': 'Store Custom Module',
    'version': '18.0.1.0.0',
    'category': 'Inventory',
    'summary': 'Custom inventory management extensions for stock operations',
    'description': """
        This module contains custom extensions for the Odoo stock module, including gate passes,
        goods receiving notes, store requisitions, store return notes, store-to-store vouchers,
        incident handling, material inspections, and custom reports.
    """,
    'depends': ['stock', 'mail', 'hr', 'account', 'web', 'web_notify', 'custom_notification','product', 'user_group', 'account', 'purchase', 'base'],
    "data": [
        "data/incident_sequence.xml",
        "data/incident_type_data.xml",
        "data/quality_inspection_sequence.xml",
        "data/sequence_data.xml",
        "data/user_card_sequence.xml",

        "security/groups.xml",
        "security/incident_rules.xml",
        "security/ir.model.access.csv",
        "security/quality_inspection_rules.xml",
        "security/store_requstition_access.xml",
        "security/store_return_note_access.xml",
        "security/user_card_rule.xml",

        "reports/good_issue_voucher_cost_report.xml",
        "reports/gate_pass_report_template.xml",
        "reports/gate_pass_report.xml",
        "reports/store_issue_templates.xml",
        "reports/store_issue.xml",
        "reports/store_return_note_report_template.xml",
        "reports/store_return_note_report.xml",
        "reports/store_to_store_voucher_report_template.xml",
        "reports/store_to_store_voucher_report.xml",
        "reports/good_issue_voucher_report_template.xml",
        "reports/good_issue_voucher_report.xml",
        
        
        "views/asset_transfer_views.xml",
        "views/incident_handle.xml",
        "views/incident.xml",
        "views/issue_voucher_view.xml",
        "views/product_product_views.xml",
        "views/quality_inspection_template_views.xml",
        "views/quality_inspection_views.xml",
        "views/res_config_settings_views.xml",
        "views/store_requsition.xml",
        "views/store_return.xml",
        "views/user_card.xml",
        "views/menu_views.xml",
        "views/gear_hider_views.xml",
        
        
        
        
        "wizard/item_gate_pass_refusal_wizard.xml",
        "wizard/store_return_note_refusal_wizard.xml",
        "wizard/store_return_received_wizard.xml",
        "wizard/store_to_store_voucher_refusal_wizard.xml"
    ],
    'qweb': [
        'static/src/components/reception_report_line/stock_reception_report_line.xml',
        'static/src/components/reception_report_main/stock_reception_report_main.xml',
        'static/src/components/reception_report_table/stock_reception_report_table.xml',
        'static/src/stock_forecasted/forecasted_buttons.xml',
        'static/src/stock_forecasted/forecasted_details.xml',
        'static/src/stock_forecasted/forecasted_graph.xml',
        'static/src/stock_forecasted/forecasted_header.xml',
        'static/src/stock_forecasted/forecasted_warehouse_filter.xml',
        'static/src/stock_forecasted/stock_forecasted.xml',
        'static/src/views/list/inventory_report_list.xml',
        'static/src/widgets/stock_rescheduling_popover.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'store/static/src/css/statusbar.css',
            'store/static/src/js/quality_result_widget.js',
            'store/static/src/xml/quality_result_widget.xml',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}