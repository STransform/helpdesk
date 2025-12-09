#!/usr/bin/env python3
"""
Script to delete cached views that reference logistic_phone
Run this with: python3 fix_view_cache.py
"""

import psycopg2
from psycopg2 import sql

# Database connection details
DB_NAME = "nid_helpdesk_db"
DB_USER = "odoo"
DB_PASSWORD = "odoo"  # Change if different
DB_HOST = "localhost"
DB_PORT = "5432"

try:
    # Connect to database
    conn = psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT
    )
    
    cursor = conn.cursor()
    
    print("Connected to database successfully!")
    
    # Delete problematic views
    queries = [
        "DELETE FROM ir_ui_view WHERE name = 'Supervisor Ticket Prefill'",
        "DELETE FROM ir_ui_view WHERE key = 'odoo_website_helpdesk.supervisor_ticket_form_prefill'",
        "DELETE FROM ir_ui_view WHERE id = 2170",  # The exact view causing the issue
    ]
    
    for query in queries:
        try:
            cursor.execute(query)
            deleted = cursor.rowcount
            if deleted > 0:
                print(f"✓ Deleted {deleted} row(s): {query[:50]}...")
        except Exception as e:
            print(f"✗ Query failed: {query[:50]}... Error: {e}")
    
    # Commit changes
    conn.commit()
    print("\n✓ All changes committed successfully!")
    print("✓ You can now restart Odoo")
    
    cursor.close()
    conn.close()
    
except psycopg2.Error as e:
    print(f"✗ Database error: {e}")
except Exception as e:
    print(f"✗ Error: {e}")
