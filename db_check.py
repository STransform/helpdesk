
import odoo
from odoo import api, SUPERUSER_ID
import sys

def check_database(env):
    print("\n" + "="*50)
    print("DATABASE INTEGRITY CHECK")
    print("="*50)
    
    # 1. Check Record Counts & Samples
    models = {
        'Base': 'ticket.helpdesk',
        'Cloud': 'ticket.helpdesk.cloud',
        'Software': 'ticket.helpdesk.software',
        'Hardware': 'ticket.helpdesk.hardware'
    }
    
    table_ids = {}
    
    for label, model_name in models.items():
        try:
            model = env[model_name].sudo()
            count = model.search_count([])
            ids = model.search([], limit=5, order='id desc').ids
            table_ids[label] = set(model.search([]).ids)
            print(f"\nModel: {model_name} ({label})")
            print(f"Count: {count}")
            print(f"Sample IDs: {ids}")
            print(f"Table Name: {model._table}")
            print(f"Inheritance: {model._inherit}")
            if hasattr(model, '_inherits'):
                print(f"Delegation (_inherits): {model._inherits}")
        except Exception as e:
            print(f"ERROR checking {model_name}: {e}")

    # 2. Check Collisions
    print("\n--- Collisions Check (Same ID in multiple tables) ---")
    base = table_ids.get('Base', set())
    cloud = table_ids.get('Cloud', set())
    soft = table_ids.get('Software', set())
    hard = table_ids.get('Hardware', set())
    
    # Base vs Cloud
    b_c = base.intersection(cloud)
    if b_c:
        print(f"[WARNING] {len(b_c)} IDs exist in BOTH Base and Cloud! First 5: {list(b_c)[:5]}")
        # Check if they act like delegation (usually creation date matches)
        common_id = list(b_c)[0]
        base_rec = env['ticket.helpdesk'].browse(common_id)
        cloud_rec = env['ticket.helpdesk.cloud'].browse(common_id)
        print(f"  Sample Collision ID {common_id}:")
        print(f"    Base Subject: {base_rec.name}")
        print(f"    Cloud Subject: {cloud_rec.name}")
    else:
        print("[OK] No ID overlap between Base and Cloud")

    # Cloud vs Software
    c_s = cloud.intersection(soft)
    if c_s:
         print(f"[INFO] {len(c_s)} IDs overlap between Cloud and Software (Expected if separate tables)")
    else:
         print("[INFO] No ID overlap between Cloud and Software")

if __name__ == "__main__":
    # Standard Odoo Script Boilerplate
    try:
        if odoo.tools.config['db_name']:
             registry = odoo.registry(odoo.tools.config['db_name'])
             with registry.cursor() as cr:
                 env = api.Environment(cr, SUPERUSER_ID, {})
                 check_database(env)
    except Exception as e:
        print(f"Script Error: {e}")
