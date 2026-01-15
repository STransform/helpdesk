#!/bin/bash
# Hardware Support Module Upgrade Script

echo "=========================================="
echo "Upgrading odoo_website_helpdesk module..."
echo "=========================================="

cd /home/simon/otechhelpdesk/nid_helpdesk_system

# Activate virtual environment
source .venv/bin/activate

# Upgrade the module
python3 odoo-bin -c odoo.conf -u odoo_website_helpdesk --stop-after-init

echo ""
echo "=========================================="
echo "Upgrade complete!"
echo "Please restart your Odoo server normally."
echo "=========================================="
