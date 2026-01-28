# -*- coding: utf-8 -*-
{
    'name': "Website Helpdesk Management",
    'version': '18.0.1.0.21',  
    'category': 'Website',
    'summary': "Comprehensive Helpdesk Management System",
    'description': """Helpdesk Management System for Odoo 18 - Full NID ,Cloud ,Software and Hardware Support""",
    'author': "Simon Temesgen",
    'website': "https://www.malkaa.com",
    'license': 'LGPL-3',
    'depends': [
        
        'base',
        'mail',
        'website',
       
        'project',
        'advanced_project_management_system',
        'portal',
        'sale_project',
        'hr_timesheet',
        'custom_notification',
       
        'contacts',
        'auth_signup',
        'web_login_styles'
    ],

    'data': [
        # Security
        'security/odoo_website_helpdesk_groups.xml',
        'security/ir.model.access.csv',
        'security/odoo_website_helpdesk_security.xml',

        # Data
        'data/helpdesk_category_data.xml',
        'data/helpdesk_replay_template_data.xml',
        'data/helpdesk_type_data.xml',
        'data/ir_cron_data.xml',
        'data/ir_sequence_data.xml',
        'data/activate_lang.xml',
        'data/mail_template_data.xml',
        'data/faq_demo.xml',
        'data/ticket_stage_data.xml',
        'data/website_form_whitelist.xml',

        # Views & Actions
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
        'views/signup.xml',
        'views/update_profile.xml',
        'views/website_form.xml',
        'views/website_faq.xml',
        'views/helpdesk_location_view.xml',
        'views/kit_type_view.xml',
        'views/helpdesk_menu_views.xml',
        'views/reporting_views.xml',
        'views/external_user_sync_wizard_views.xml',
        'views/external_user_sync_wizard_views.xml',

        # Software Support
        'views/software_dashboard_action.xml',
        'views/software_report_action.xml',
        'views/software_menu_views.xml',
        'views/software_support_views.xml',
        'views/software_wizard_views.xml',
        'views/software_website_templates.xml',

        # Cloud Support
        'views/cloud_actions.xml',
        'views/cloud_menus.xml',
        'views/cloud_views.xml',
        'views/cloud_website_templates.xml',
        
        # Hardware Support
        'views/hardware_actions.xml',
        'views/hardware_wizard_views.xml',
        'views/hardware_support_views.xml',
        'views/hardware_website_templates.xml',
        'views/hardware_menus.xml',

        # Other
        'views/consent_form_type_views.xml',
        'views/assign_cities_wizard_views.xml',
        'views/portal_my_tickets.xml',
        'views/home_page.xml',
        'views/faq_views.xml',
        'views/website_templates.xml',
        'views/helpdesk_selection.xml',

        # Reports (QWeb PDF Reports)
        'report/helpdesk_ticket_report_template.xml',
        'report/report_helpdesk_ticket.xml',
        'report/cloud_ticket_report_template.xml',
        'report/software_ticket_report_template.xml',
        'report/hardware_ticket_report_template.xml',

        'views/helpdesk_ticket_form_prefill.xml',
        'views/escalated_tickets_view.xml',
        'views/res_users_views.xml',
        'views/cloud_resolve_wizard_view.xml',
        'views/portal_menu.xml',
    ],

    'assets': {
        'web.assets_frontend': [
            '/odoo_website_helpdesk/static/src/css/portal_tickets.css',
            '/odoo_website_helpdesk/static/src/js/ticket_details.js',
            '/odoo_website_helpdesk/static/src/js/portal_search.js',
            '/odoo_website_helpdesk/static/src/js/multiple_product_choose.js',
            '/odoo_website_helpdesk/static/src/js/website_form_finance.js',
            '/odoo_website_helpdesk/static/src/js/cloud_ticket_form.js',
            '/odoo_website_helpdesk/static/src/js/cloud_issue_time_validation.js',
            '/odoo_website_helpdesk/static/src/js/cloud_ticket_validation.js',
            '/odoo_website_helpdesk/static/src/js/software_ticket_validation.js',
            '/odoo_website_helpdesk/static/src/js/website_helpdesk_logistic.js',
            '/odoo_website_helpdesk/static/src/js/signup_validation.js',
            '/odoo_website_helpdesk/static/src/js/signup_support_type.js',
            '/odoo_website_helpdesk/static/src/js/hardware_form.js',
            
          
        ],

      'web.assets_backend': [
            # Core Components
            '/odoo_website_helpdesk/static/src/js/card.js',
            '/odoo_website_helpdesk/static/src/xml/card.xml',

            '/odoo_website_helpdesk/static/src/js/chart_renderer.js',
            '/odoo_website_helpdesk/static/src/xml/chart_renderer.xml',
            '/odoo_website_helpdesk/static/src/js/helpdesk_dashboard.js',
            '/odoo_website_helpdesk/static/src/xml/helpdesk_dashboard.xml',
            '/odoo_website_helpdesk/static/src/js/software_dashboard.js',
            '/odoo_website_helpdesk/static/src/js/cloud_dashboard.js',
            '/odoo_website_helpdesk/static/src/xml/software_dashboard.xml',
            '/odoo_website_helpdesk/static/src/xml/cloud_dashboard.xml',
            '/odoo_website_helpdesk/static/src/xml/hardware_dashboard.xml', 
            '/odoo_website_helpdesk/static/src/js/hardware_dashboard.js', 
            '/odoo_website_helpdesk/static/src/xml/hardware_report.xml',
            '/odoo_website_helpdesk/static/src/js/hardware_report.js',

            # Reports
            '/odoo_website_helpdesk/static/src/js/software_report.js',
            '/odoo_website_helpdesk/static/src/js/cloud_helpdesk_report.js',
            '/odoo_website_helpdesk/static/src/xml/software_report.xml',
            '/odoo_website_helpdesk/static/src/xml/cloud_report.xml',
            '/odoo_website_helpdesk/static/src/xml/helpdesk_report.xml',

            # report
            '/odoo_website_helpdesk/static/src/js/helpdesk_report.js',
             
            '/odoo_website_helpdesk/static/src/js/kanban_issue_fixed.js',

            '/odoo_website_helpdesk/static/src/css/helpdesk.css',

            'https://cdnjs.cloudflare.com/ajax/libs/moment.js/2.29.4/moment.min.js',
            'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css',
            'https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js',
        ],
    },

    'images': ['static/description/banner.jpg'],
    'installable': True,
    'auto_install': False,
    'application': False,
}