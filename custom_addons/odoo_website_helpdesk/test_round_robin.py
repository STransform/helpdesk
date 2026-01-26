
def test_round_robin_logic():
    try:
        print("\n=== Starting Smart Round Robin Verification ===")
        
        # 1. Setup Data
        # Create a dedicated test group to isolate logic
        group_obj = env['res.groups']
        user_obj = env['res.users']
        ticket_obj = env['ticket.helpdesk.cloud']
        
        # Clean up previous runs if committed (though we will rollback)
        test_group = group_obj.search([('name', '=', 'Test RR Group')], limit=1)
        if not test_group:
            test_group = group_obj.create({'name': 'Test RR Group'})
        
        # Create 3 Test Users
        users = []
        for i in range(1, 4):
            login = f'test_rr_user_{i}@example.com'
            user = user_obj.search([('login', '=', login)], limit=1)
            if not user:
                user = user_obj.create({
                    'name': f'RR User {i}',
                    'login': login,
                    'email': login,
                    'groups_id': [(4, test_group.id)]
                })
            else:
                user.write({'groups_id': [(4, test_group.id)]})
            users.append(user)
            
        print(f"Test Users: {[u.name for u in users]}")
        
        # Override the group reference in the method TEMPORARILY for testing
        # We can't easily patch the Ref in the model code from here without monkeypatching
        # simpler approach: We will manually call _get_next_available_user on a dummy ticket
        # But we want to test the CREATE flow.
        
        # Problem: The create method hardcodes 'odoo_website_helpdesk.helpdesk_cloud_engineer'.
        # We need to make our test users members of THAT group to testing 'create'.
        # OR we just test `_get_next_available_user` logic directly.
        # Testing logic directly is safer and cleaner than messing with real groups/permutations.
        
        print("\n--- Testing `_get_next_available_user` Logic Directly ---")
        
        # Mock a ticket instance (doesn't need to be saved)
        ticket = ticket_obj.new({})
        
        # Ensure clean state: Create dummy tickets to set the 'Last Assigned' to known state
        # We will create real tickets but rollback later
        
        # Clear existing assignments for these users (in this transaction) so tests are deterministic
        # (Actually difficult to clear history, so we relying on 'Last Created')
        
        print("\nStep 1: Verify Initial Assignment (Should be User 1 or Next after existing)")
        # To make it deterministic, let's "seed" the last assignment
        # Create a ticket assigned to User 3, so next should be User 1
        ticket_seed = ticket_obj.create({
            'subject': 'Seed Ticket',
            'issue_type': 'technical',
            'severity': 'normal',
            'description': 'Seed',
            'assigned_user_id': users[2].id, # User 3
            'stage_id': env.ref('odoo_website_helpdesk.stage_done').id, # Done, so not busy
            'issue_fixed': 'yes'
        })
        print(f"Seeded Last User: {users[2].name}")
        
        # Logic Check
        next_user = ticket._get_next_available_user(test_group)
        print(f"Next User Logic says: {next_user.name} (Expected: RR User 1)")
        
        if next_user != users[0]:
            print("!! Mismatch in Step 1")
            
        # Step 2: Test Busy Skip
        # User 1 is free. User 2 is Busy. User 3 is Free.
        # If we assign to User 1 now, next should be User 2, but if User 2 is busy, it should skip to User 3.
        
        # Make User 2 Busy
        print("\nStep 2: Testing Busy Skip")
        busy_ticket = ticket_obj.create({
            'subject': 'Busy Ticket for User 2',
            'issue_type': 'technical', 
            'severity': 'normal',
            'description': 'Busy',
            'assigned_user_id': users[1].id, # User 2
            'stage_id': env.ref('odoo_website_helpdesk.stage_in_progress').id, # In Progress
            'issue_fixed': 'no'
        })
        print(f"Created Busy Ticket for: {users[1].name}")
        
        # Now assume current last assigned was User 1
        # Create a ticket assigned to User 1 to set the cursor
        seed_2 = ticket_obj.create({
            'subject': 'Seed Ticket 2',
            'issue_type': 'technical',
            'description': 'Seed 2',
            'assigned_user_id': users[0].id, # User 1
            'stage_id': env.ref('odoo_website_helpdesk.stage_done').id,
            'issue_fixed': 'yes'
        })
        print(f"Seeded Last User: {users[0].name}")
        
        # Now ask for next user. 
        # Seq: User 1 (Last) -> User 2 (Busy) -> User 3 (Free). Result should be User 3.
        next_user_2 = ticket._get_next_available_user(test_group)
        print(f"Next User Logic says: {next_user_2.name} (Expected: RR User 3)")
        
        if next_user_2 != users[2]:
             print(f"!! Mismatch in Step 2. Got {next_user_2.name} but expected RR User 3")
        else:
             print("SUCCESS: Skipped Busy User 2")

        # Step 3: Test All Busy (Fallback)
        print("\nStep 3: Testing All Busy Fallback")
        # Make User 3 Busy too
        busy_ticket_2 = ticket_obj.create({
            'subject': 'Busy Ticket for User 3',
            'issue_type': 'technical',
            'description': 'Busy 3',
            'assigned_user_id': users[2].id, 
            'stage_id': env.ref('odoo_website_helpdesk.stage_in_progress').id,
        })
        # Make User 1 Busy too (reuse seed_2? no it is done. create new)
        busy_ticket_1 = ticket_obj.create({
            'subject': 'Busy Ticket for User 1',
            'issue_type': 'technical',
            'description': 'Busy 1',
            'assigned_user_id': users[0].id,
            'stage_id': env.ref('odoo_website_helpdesk.stage_in_progress').id,
        })
        
        # All 1, 2, 3 are Busy.
        # Last assigned was User 1 (from seed_2).
        # Normal RR would be User 2.
        # Logic should try 2 (busy), 3 (busy), 1 (busy), then fallback to 2.
        
        next_user_3 = ticket._get_next_available_user(test_group)
        print(f"Next User Logic says: {next_user_3.name} (Expected Fallback: RR User 2)")
        
        if next_user_3 != users[1]:
             print(f"!! Mismatch in Step 3. Got {next_user_3.name} but expected RR User 2")
        else:
             print("SUCCESS: Fallback worked correctly")
             
        print("\n=== Verification Completed ===")
        env.cr.rollback()
        print("(Database rolled back)")
        
    except Exception as e:
        print(f"!!! Error: {e}")
        import traceback
        traceback.print_exc()
        env.cr.rollback()

test_round_robin_logic()
