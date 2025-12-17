from odoo import api, SUPERUSER_ID

def run_debug(env):
    print("--- START DEBUG ---")
    Ticket = env['ticket.helpdesk'].sudo()
    user = env.user
    print(f"Current User: {user.name} (ID: {user.id})")
    
    # 1. Technical Escalated Count
    tech_domain = [('category_id.code', '=', 'TECH'), ('escalated', '=', True)]
    tech_count = Ticket.search_count(tech_domain)
    print(f"Technical Escalated Count (All Time): {tech_count}")
    
    if tech_count == 0:
        print(" -> Checking if ANY escalated tickets exist:")
        any_esc = Ticket.search_count([('escalated', '=', True)])
        print(f" -> Total Escalated Tickets in DB: {any_esc}")

    # 2. Manager Escalated Count (No filtering by category for simplicity first)
    man_escalated_domain = ['|', '|', ('escalated', '=', True), ('forwarded_to_manager', '=', True), ('escalated_to_ceo', '=', True)]
    man_count = Ticket.search_count(man_escalated_domain)
    print(f"Manager Escalated Count (All Time, Broad): {man_count}")
    
    # Detailed breakdown
    escalated = Ticket.search_count([('escalated', '=', True)])
    forwarded = Ticket.search_count([('forwarded_to_manager', '=', True)])
    ceo = Ticket.search_count([('escalated_to_ceo', '=', True)])
    print(f"Breakdown: Escalated={escalated}, Forwarded={forwarded}, CEO={ceo}")
    
    print("--- END DEBUG ---")

try:
    run_debug(env)
except Exception as e:
    print(e)
