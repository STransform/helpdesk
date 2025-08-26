{
    "name": "Session Expiration Handler",
    "version": "18.0",
    "author": "BlueBox Microsystems",
    "maintainer": "emilio.araujo@gmai.com",
    "summary": "Session Expiration Handler for Odoo",
    "description": """
    This module disable all inactive sessions since a given delay. 
    """,
    "license": "AGPL-3",
    "category": "Tools/Session Expiration Handler",
    "auto_install": False,
    "installable": True,
    "development_status": "Production/Stable",
    "depends": ["base", "base_setup", "web", "auth_signup"],
    "images": ["static/description/images/cover_image.png"],
    "data": [
        "views/session_expired.xml",
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "session_expiration_handler/static/src/js/session_timeout.js",
        ],
    },
}
