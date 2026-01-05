
def test_portal_logic():
    try:
        print("\n--- Starting Test Portal Fetch ---")
        Tickets = env['ticket.helpdesk'].sudo()
        Cloud = env['ticket.helpdesk.cloud'].sudo()
        Software = env['ticket.helpdesk.software'].sudo()

        partner = env['res.partner'].sudo().search([], limit=1)
        if not partner:
            print("No partner found, skipping.")
            return

        print(f"Testing for Partner: {partner.name} (ID: {partner.id})")

        # Create dummy tickets if needed (optional, just query logic check)
        # NID
        Tickets.create({'subject': 'Test NID', 'description': 'desc', 'customer_id': partner.id})
        # Cloud
        Cloud.create({'subject': 'Test Cloud', 'description': 'desc', 'issue_type': 'technical', 'customer_id': partner.id})
        # Software
        Software.create({'subject': 'Test Software', 'description': 'desc', 'project_type': 'in_house', 'customer_id': partner.id})

        # Logic from controller
        t1 = Tickets.search([('customer_id', '=', partner.id)])
        t2 = Cloud.search([('customer_id', '=', partner.id)])
        t3 = Software.search([('customer_id', '=', partner.id)])

        all_tickets = list(t1) + list(t2) + list(t3)
        sorted_tickets = sorted(all_tickets, key=lambda x: x.create_date or '', reverse=True)

        print(f"Total Tickets Found: {len(sorted_tickets)}")
        for t in sorted_tickets:
            print(f" - [{t._name}] ID: {t.id} Date: {t.create_date} Subject: {t.name}")

        env.cr.rollback() # Don't keep junk
        print("--- Test Completed Successfully (Rolled Back) ---")

    except Exception as e:
        print(f"!!! Test Failed: {e}")
        import traceback
        traceback.print_exc()
        env.cr.rollback()

test_portal_logic()
