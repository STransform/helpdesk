
import logging
import sys

# Configure logging to ensure we see the output
logging.basicConfig(stream=sys.stdout, level=logging.INFO)
logger = logging.getLogger('odoo.addons.odoo_website_helpdesk.models.ticket_helpdesk')
logger.setLevel(logging.INFO)

try:
    # Find a user with Manager access
    manager_group = env.ref('odoo_website_helpdesk.helpdesk_manager', raise_if_not_found=False)
    user = env.user
    if manager_group and manager_group.users:
        user = manager_group.users[0]
        print(f"Switching to Manager user: {user.name} (ID: {user.id})")
        env = env(user=user)
    else:
        print(f"No manager found, using current user: {user.name}")

    # Call the method
    print("Calling get_dashboard_data(filter_category='all')...")
    data = env['ticket.helpdesk'].get_dashboard_data(filter_category='all')
    
    print("\n--- RESULT ---")
    print(f"Dashboard Type: {data.get('dashboard_type')}")
    
    if 'manager_chart_pie' in data:
        print(f"Manager Chart Pie Data: {data['manager_chart_pie']}")
    else:
        print("Manager Chart Pie Data NOT FOUND")
        
    if 'technical_chart_pie' in data:
         print(f"Technical Chart Pie Data: {data['technical_chart_pie']}")

except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
