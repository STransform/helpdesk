{
    'name': 'Odoo Debrand',
    'version': '18.0',
    'category': 'Extra Tools',
    'summary': 'Comprehensive Odoo debranding: block links, replace text, remove enterprise features, disable online bindings.',
    'description': """
Comprehensive Odoo debranding module that:
- Blocks outgoing requests to Odoo domains and replaces on-screen mentions with 'the system'.
- Removes enterprise modules and settings.
- Disables online features like publisher warranty.
- Debrands portal and user menu.
    """,
    'author': 'Daniel Geremew',
    'website': 'https://github.com/daniellmim/odoo_debrand',
    'depends': ['web'],
    'data': [],
    'assets': {
        'web.assets_backend': [
            'odoo_debrand/static/src/js/replace_odoo_text.js',
        ],
    },
    'installable': True,
    'auto_install': False,
    'license': 'LGPL-3',
}