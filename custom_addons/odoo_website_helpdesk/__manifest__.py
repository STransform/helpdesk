# -*- coding: utf-8 -*-
{
    'name': "Website Helpdesk Management",
    'version': '18.0.1.0.3',
    'category': 'Website',
    'summary': """The website allows creation of tickets and submitted to supervisors and finally technical support team ,logistic,finance ,and manager will handle it.""",
    'description': """Website Helpdesk Management for Odoo 18""",
    'author': "Simon Temesgen",
    'website': "https://www.malkaa.com",
    'depends': [
        'website', 'base', 'project', 'sale_project', 'hr_timesheet',
        'custom_notification', 'mail', 'contacts'
    ],


    'data': [
       
        'security/odoo_website_helpdesk_groups.xml',  

     
        'security/ir.model.access.csv',                 
        'security/odoo_website_helpdesk_security.xml',    

     
        'data/helpdesk_category_data.xml',
        'data/helpdesk_replay_template_data.xml',
        'data/helpdesk_type_data.xml',
        'data/ir_cron_data.xml',
        'data/ir_sequence_data.xml',
        'data/mail_template_data.xml',
        'data/faq_demo.xml',
        'data/ticket_stage_data.xml',
        'data/website_form_whitelist.xml',


     
        'views/helpdesk_dashboard_action.xml',
        'views/helpdesk_category_views.xml',
        'views/helpdesk_tag_views.xml',
        'views/helpdesk_type_views.xml',
        'views/merge_ticket_views.xml',
        'views/portal_templates.xml',
        'views/rating_form.xml',
        'views/res_config_settings_views.xml',
        'views/team_helpdesk_views.xml',
        'views/ticket_helpdesk_views.xml',
        'views/ticket_stage_views.xml',
        'views/website_form.xml',
        'views/website_faq.xml',
        'views/helpdesk_location_view.xml',
        'views/kit_type_view.xml',
        'views/helpdesk_menu_views.xml',
        'views/consent_form_type_views.xml',

        'views/assign_cities_wizard_views.xml',
        'views/portal_my_tickets.xml',
        'views/faq_views.xml',
        'report/helpdesk_ticket_report_template.xml',
        'report/report_helpdesk_ticket.xml',
        'views/helpdesk_ticket_form_prefill.xml',
    ],

    'assets': {
        'web.assets_frontend': [
            '/odoo_website_helpdesk/static/src/js/ticket_details.js',
            '/odoo_website_helpdesk/static/src/js/portal_search.js',
            '/odoo_website_helpdesk/static/src/js/multiple_product_choose.js',
            '/odoo_website_helpdesk/static/src/js/website_form_finance.js',
            'odoo_website_helpdesk/static/src/js/website_helpdesk.js',
            'odoo_website_helpdesk/static/src/js/website_helpdesk_logistic.js',
        ],

        'web.assets_backend': [
            '/odoo_website_helpdesk/static/src/js/helpdesk_dashboard.js',
            '/odoo_website_helpdesk/static/src/js/card.js',
            '/odoo_website_helpdesk/static/src/js/chart_renderer.js',
            '/odoo_website_helpdesk/static/src/js/kanban_issue_fixed.js',
             '/odoo_website_helpdesk/static/src/js/helpdesk_report.js',
            '/odoo_website_helpdesk/static/src/xml/helpdesk_report.xml',
            '/odoo_website_helpdesk/static/src/xml/helpdesk_dashboard.xml',
            '/odoo_website_helpdesk/static/src/xml/card.xml',
            '/odoo_website_helpdesk/static/src/xml/chart_renderer.xml',
            '/odoo_website_helpdesk/static/src/css/helpdesk.css',
            'https://cdnjs.cloudflare.com/ajax/libs/moment.js/2.29.4/moment.min.js',
            'https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js',
            'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css',
            'https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js',
        ],
    },

    'images': ['static/description/banner.jpg'],
    'license': 'LGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}