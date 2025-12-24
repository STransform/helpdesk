import odoo
from odoo import api, SUPERUSER_ID

def check_users(env):
    print("Checking latest 5 users/partners...")
    partners = env['res.partner'].search([], order='create_date desc', limit=5)
    for p in partners:
        print(f"Partner: {p.name}, Email: {p.email}, Support Type: {p.support_type}, Created: {p.create_date}")

    print("\nChecking latest 5 ticket.helpdesk.cloud records...")
    tickets = env['ticket.helpdesk.cloud'].search([], order='create_date desc', limit=5)
    for t in tickets:
        print(f"Cloud Ticket: {t.name}, Subject: {t.subject}, Created: {t.create_date}")
