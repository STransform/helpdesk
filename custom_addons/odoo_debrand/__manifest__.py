{
    'name': 'Odoo Debrand',
    'version': '18.0',
    'category': 'Extra Tools',
    'summary': 'Comprehensive Odoo debranding: replace text, remove enterprise features, disable online bindings, debrand portal.',
    'description': """
Comprehensive Odoo debranding module that:
- Replaces "Odoo" mentions with "the system" in the user interface.
- Removes enterprise modules and settings.
- Disables online features like publisher warranty.
- Debrands portal and user menu.
    """,
    'author': 'Daniel Geremew',
    'website': 'https://github.com/daniellmim/odoo_debrand',
    'depends': ['web', 'mail', 'portal', 'base_setup'],
    'data': [
        'views/ir_ui_menu.xml',
        'views/portal_templates.xml',
        'views/res_config_settings_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'odoo_debrand/static/src/js/replace_odoo_text.js',
            'odoo_debrand/static/src/js/user_menu_items.esm.js',
        ],
        'web.assets_frontend': [
            'odoo_debrand/static/src/js/prevent_redirect.js',
            'odoo_debrand/static/src/js/replace_odoo_text.js',
        ],
    },
    'installable': True,
    'auto_install': False,
    'license': 'LGPL-3',
}