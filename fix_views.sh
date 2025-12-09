#!/bin/bash
# Fix cached view issue by deleting problematic views from database

echo "🔧 Fixing cached view issue..."
echo ""

# Run SQL commands
PGPASSWORD=odoo psql -U odoo -d nid_helpdesk_db <<EOF
-- Delete problematic views
DELETE FROM ir_ui_view WHERE id = 2170;
DELETE FROM ir_ui_view WHERE name = 'Supervisor Ticket Prefill';
DELETE FROM ir_ui_view WHERE key = 'odoo_website_helpdesk.supervisor_ticket_form_prefill';

-- Show result
SELECT 'Views deleted successfully!' AS status;
EOF

echo ""
echo "✅ Done! Now restart Odoo with:"
echo "   ./odoo-bin -c odoo.conf -u odoo_website_helpdesk -d nid_helpdesk_db"
