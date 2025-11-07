{
    "name": "Odoo Superset Embed Dynamic",
    "version": "16.0",
    "author": "Chala Olani",
    "depends": ["base", "web"],
    "category": "Dashboard",
    "data": [
        'security/ir.model.access.csv',
        'views/superset_settings_views.xml',
        'views/superset_dashboard_views.xml',
        'views/iframe_template.xml',
        'views/menu.xml',
    ],
    "assets": {
        "web.assets_backend": [
            'odoo_apache_superset/static/src/js/iframe_field.js',
            'odoo_apache_superset/static/src/xml/iframe_field_template.xml',
        ],
    },
    "installable": True,
    "application": True,
}
