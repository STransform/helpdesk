Lost Items Handle Module
Overview
The lost.items.handle module is a custom Odoo module designed to manage lost items within an inventory system. It allows employees to report lost items, choose a handling method (Payment, Replacement, or Tolerate), and process them through a workflow involving purchase orders, inventory adjustments, and user card updates. The module integrates with Odoo's stock, purchase, and hr modules to ensure seamless inventory and employee management.
Features

Lost Item Reporting: Create records for lost items with details like employee, department, and lost quantities.
Handling Methods:
Payment: Requires proof of payment (PDF, JPEG, PNG) and matching payment amount.
Replacement: Creates a purchase order (in draft state) and updates warehouse stock upon creation.
Tolerate: Requires a reason for tolerating the loss without further action.


Workflow:
States: Draft, In Progress, Approved, Cancelled.
Actions: Choose Method, Process Handling, Approve, Cancel.


Purchase Order Integration:
Creates a purchase order for Replacement, displayed in a card with a clickable number.
Redirects to the purchase order form for manual confirmation.


Inventory and User Card Updates:
Updates warehouse stock for Replacement when the purchase order is created.
Reduces quantities from the employee's user.card for all handling methods upon approval.


Notifications: Sends custom notifications to managers and employees at key workflow stages.
Cron Job: Sends weekly reminders for unpaid Payment records.
Form View Card: Displays a visually distinct card with purchase order details for Replacement records.

Dependencies

Odoo modules: stock, purchase, hr
Custom model: user.card (assumed to exist for employee inventory tracking)
Custom model: custom.notification (for notifications)

Installation

Place the Module:

Copy the store module folder to your Odoo addons directory (e.g., /home/lati/src/otech-erp/custom_addons/).
Ensure the directory structure includes:store/
├── __init__.py
├── __manifest__.py
├── models/
│   ├── __init__.py
│   ├── lost_items_handle.py
│   └── other_models.py
├── views/
│   └── lost_items_handle_view.xml
├── data/
│   └── lost_items_automated_actions.xml




Update the Module List:

Run the Odoo server with the --update flag:odoo-bin -c /home/lati/src/otech-erp/odoo.conf -u store




Install the Module:

Log in to Odoo with admin privileges.
Go to Apps > Update Apps List.
Search for store and click Install.


Verify Dependencies:

Ensure stock, purchase, and hr modules are installed.
Confirm that user.card and custom.notification models are available or adjust the code if using different models.



Usage

Create a Lost Item Record:

Navigate to the Lost Items menu (configured via action_lost_items_handle).
Create a new record, specifying:
Reference, Employee, Department, Manager, Category, Reason, and Handling Method.
Add lines in Requisition Lines with Product, Quantity Lost, and Unit of Measurement.




Process the Record:

Choose Method: Select Payment, Replacement, or Tolerate in Draft state and click Choose Method to move to In Progress.
Process Handling:
Payment: Upload proof (PDF/JPEG/PNG) and enter the payment amount matching the total amount owed.
Replacement: Creates a purchase order (in draft) and updates warehouse stock. A pop-up redirects to the purchase order form, and a card displays the clickable purchase order number.
Tolerate: Provide a tolerate reason.


Approve: Validates conditions (e.g., purchase order in purchase or done for Replacement) and reduces quantities from the employee's user.card.
Cancel: Cancels the record and any draft/sent purchase orders.


Manual Purchase Order Confirmation:

For Replacement, go to Purchase > Purchase Orders, open the created purchase order, and click Confirm Order.
Validate the receipt in Inventory > Receipts to move the purchase order to done.


Check Notifications:

Managers receive notifications when methods are chosen or records are ready for approval.
Employees receive notifications on approval or cancellation.



Testing

Module Installation:

Verify the store module installs without errors:tail -f /home/lati/src/otech-erp/odoo.log


Check for “Modules loaded successfully”.


Replacement Flow:

Create a record with handling_method = replacement.
Click Process Handling and verify:
Pop-up with “Purchase Order PO00001 has been created…” redirects to the purchase order form.
Purchase order is in draft state.
Card appears in the form with a clickable purchase order number.
Stock quantities increase in the warehouse (Inventory > Products > Quantity).


Manually confirm the purchase order and validate its receipt.
Click Approve and verify the record moves to approved and user.card quantities decrease.


Payment and Tolerate Flows:

Create records with handling_method = payment or tolerate.
For Payment, upload a proof and set payment_amount.
For Tolerate, enter a tolerate_reason.
Click Process Handling and Approve, verifying:
No warehouse stock updates.
user.card quantities decrease.




Cancel Action:

Create a Replacement record, process it, and click Cancel.
Verify the purchase order (in draft) is canceled and the record moves to cancelled.


Check Logs:

Monitor logs for stock and user card updates:tail -f /home/lati/src/otech-erp/odoo.log


Look for messages like “Updated stock quantity for product X” and “Reduced quantity X for product Y on user card”.


Database Queries:

Verify purchase order state:SELECT id, name, state FROM purchase_order WHERE id = <purchase_order_id>;


Check stock quantities:SELECT product_id, location_id, quantity FROM stock_quant WHERE product_id = <product_id>;





Debugging

Module Fails to Load:

Check the log file for errors (tail -f /home/lati/src/otech-erp/odoo.log).
Ensure all dependencies (stock, purchase, hr) are installed.
Verify user.card and custom.notification models exist or adjust the code.


Purchase Order Issues:

If action_approve fails, check the purchase order state:SELECT id, name, state FROM purchase_order WHERE id = <purchase_order_id>;


Manually update if needed:UPDATE purchase_order SET state = 'purchase' WHERE id = <purchase_order_id>;




Stock or User Card Errors:

Verify warehouse and user.card records exist.
Check stock quantities:SELECT product_id, location_id, quantity FROM stock_quant WHERE product_id = <product_id>;





Notes

Custom Styling: Enhance the card appearance by adding a CSS file:
<template id="assets_backend" inherit_id="web.assets_backend">
    <xpath expr="." position="inside">
        <link rel="stylesheet" href="/store/static/src/css/lost_items.css"/>
    </xpath>
</template>

Create /store/static/src/css/lost_items.css:
.oe_card {
    border: 1px solid #d3d3d3;
    border-radius: 8px;
    padding: 15px;
    background-color: #f8f9fa;
    margin: 10px 0;
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}
.oe_card h3 {
    margin: 0 0 10px;
    font-size: 16px;
    color: #333;
}
.oe_card p {
    margin: 5px 0;
    font-size: 14px;
}


Vendor Selection: Consider adding a vendor_id field for Replacement:
vendor_id = fields.Many2one('res.partner', string='Vendor', domain=[('supplier_rank', '>', 0)], states={'in_progress': [('readonly', False)]})



Support
For issues or enhancements, contact the development team or check the Odoo logs for detailed error messages.
Last Updated: September 20, 2025