{
    'name': 'NID Card Print',
    'version': '1.0',
    'category': 'Website/Website',
    'author': 'Simon Temesgen',
    'website': "https://www.malkaa.com",
    'summary': 'ID Card Ordering and Checkout Flow',
    'description': """
        This module implements the ID Card Ordering and Checkout Flow.
        - Browse ID Card
        - Add to Cart
        - Checkout with Login/Registration
        - Billing Details
    """,
    'depends': ['website_sale', 'auth_signup', 'portal'],
    'data': [
        'data/product_data.xml',
        'views/menus.xml',
        'views/templates.xml',
        'views/signup_templates.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
