
def test_ticket_creation():
    try:
        # env is available in odoo-bin shell
        partner_obj = env['res.partner']
        nid_obj = env['ticket.helpdesk']
        cloud_obj = env['ticket.helpdesk.cloud']
        software_obj = env['ticket.helpdesk.software']

        print("\n--- Starting Test ---")

        # 1. Create a Test Partner
        # Check if exists first to avoid clutter
        partner = partner_obj.sudo().search([('email', '=', 'test_auto_verify@example.com')], limit=1)
        if not partner:
            partner = partner_obj.sudo().create({
                'name': 'Test User Verify',
                'email': 'test_auto_verify@example.com',
                'phone': '0000000000',
            })
            print(f"Partner created: {partner.id}")
        else:
            print(f"Partner found: {partner.id}")

        # 2. Test NID Ticket Creation
        nid_vals = {
            'customer_id': partner.id,
            'customer_name': partner.name,
            'email': partner.email,
            'phone': partner.phone,
            'subject': 'Test NID Ticket Auto',
            'description': 'Automatic test description for NID',
        }
        nid_ticket = nid_obj.sudo().create(nid_vals)
        print(f"NID Ticket created: {nid_ticket.id} - {nid_ticket.name}")

        # 3. Test Cloud Ticket Creation
        cloud_vals = {
            'customer_id': partner.id,
            'user_id': env.user.id,
            'issue_type': 'technical',
            'subject': 'Test Cloud Ticket Auto',
            'description': 'Automatic test description for Cloud',
            'customer_name': partner.name,
            'email': partner.email,
            'phone': partner.phone,
        }
        cloud_ticket = cloud_obj.sudo().create(cloud_vals)
        print(f"Cloud Ticket created: {cloud_ticket.id} - {cloud_ticket.name} (Issue Type: {cloud_ticket.issue_type})")

        # 4. Test Software Ticket Creation
        software_vals = {
            'customer_id': partner.id,
            'customer_name': partner.name,
            'email': partner.email,
            'phone': partner.phone,
            'subject': 'Test Software Ticket Auto',
            'description': 'Automatic test description for Software',
            'project_type': 'Other', # Simplify
        }
        software_ticket = software_obj.sudo().create(software_vals)
        print(f"Software Ticket created: {software_ticket.id} - {software_ticket.name}")

        env.cr.commit()
        print("--- Test Completed Successfully (Changes Committed) ---")
    
    except Exception as e:
        print(f"!!! Test Failed: {e}")
        import traceback
        traceback.print_exc()
        env.cr.rollback()

test_ticket_creation()
