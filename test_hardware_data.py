#!/usr/bin/env python3
"""
Test script to verify sale orders and products exist in the database
Run this from the Odoo shell to check if there's data to display
"""

# This script should be run with: python odoo-bin shell -d nid_helpdesk -c odoo.conf
# Then paste this code

import logging
_logger = logging.getLogger(__name__)

# Check for sale orders
sale_orders = env['sale.order'].search([('state', 'in', ['sale', 'done'])])
print(f"\n{'='*60}")
print(f"SALE ORDERS CHECK")
print(f"{'='*60}")
print(f"Total confirmed sale orders: {len(sale_orders)}")

if sale_orders:
    print(f"\nFirst 5 sale orders:")
    for order in sale_orders[:5]:
        print(f"  - Order: {order.name}")
        print(f"    Customer: {order.partner_id.name} (ID: {order.partner_id.id})")
        print(f"    State: {order.state}")
        print(f"    Lines: {len(order.order_line)}")
        for line in order.order_line:
            print(f"      * {line.product_id.name} (Type: {line.product_id.type}) - Price: {line.price_unit}")
        print()

# Check customers with confirmed orders
customers = sale_orders.mapped('partner_id')
print(f"\n{'='*60}")
print(f"CUSTOMERS WITH CONFIRMED ORDERS")
print(f"{'='*60}")
print(f"Total unique customers: {len(customers)}")
for customer in customers[:10]:
    print(f"  - {customer.name} (ID: {customer.id})")

# Check sale order lines with products
print(f"\n{'='*60}")
print(f"SALE ORDER LINES WITH PRODUCTS")
print(f"{'='*60}")
lines = env['sale.order.line'].search([
    ('order_id.state', 'in', ['sale', 'done']),
    ('product_id.type', 'in', ['product', 'consu']),
])
print(f"Total sale order lines with physical products: {len(lines)}")

if lines:
    print(f"\nFirst 10 lines:")
    for line in lines[:10]:
        print(f"  - Product: {line.product_id.name}")
        print(f"    Customer: {line.order_id.partner_id.name} (ID: {line.order_id.partner_id.id})")
        print(f"    Price: {line.price_unit}")
        print(f"    Product Type: {line.product_id.type}")
        print()

print(f"\n{'='*60}")
print(f"SUMMARY")
print(f"{'='*60}")
print(f"If you see 0 sale orders or 0 customers, you need to:")
print(f"1. Create some sale orders in Odoo")
print(f"2. Confirm them (state should be 'sale' or 'done')")
print(f"3. Make sure they have products with type 'product' or 'consu'")
print(f"{'='*60}\n")
