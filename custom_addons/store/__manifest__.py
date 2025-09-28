{
    'name': 'Store Custom Module',
    'version': '18.0.1.0.0',
    'category': 'Inventory',
    'summary': 'Custom inventory management extensions for stock operations',
    'description': """
        This module contains custom extensions for the Odoo stock module, including gate passes,
        goods receiving notes, store requisitions, store return notes, store-to-store vouchers,
        lost items handling, material inspections, and custom reports.
    """,
    'depends': ['stock', 'mail', 'hr', 'account', 'web', 'web_notify', 'custom_notification','product', 'user_group', 'account', 'purchase', 'base'],
    "data": [
        "data/sequence_data.xml",

        "security/groups.xml",
        "security/ir.model.access.csv",
        "security/store_requstition_access.xml",
        "security/store_return_note_access.xml",
        "security/lost_item_rules.xml",
        "security/user_card_rule.xml",
    "security/quality_inspection_rules.xml",

        "reports/good_issue_voucher_cost_report.xml",

        "views/issue_voucher_view.xml",
        "views/lost_items_handle.xml",
        "views/lost_items.xml",
        "views/product_product_views.xml",
        "views/store_requsition.xml",
        "views/store_return.xml",
        "views/asset_transfer_views.xml",
        "views/user_card_views.xml",
        "views/user_card.xml",
    "views/quality_inspection_views.xml",
        "views/quality_inspection_template_views.xml",
        "views/menu_views.xml",
        'views/res_config_settings_views.xml',
        
        "report/gate_pass_report_template.xml",
        "report/gate_pass_report.xml",
        "report/store_issue_templates.xml",
        "report/store_issue.xml",
        "report/store_return_note_report_template.xml",
        "report/store_return_note_report.xml",
        "report/store_to_store_voucher_report_template.xml",
        "report/store_to_store_voucher_report.xml",
        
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
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}