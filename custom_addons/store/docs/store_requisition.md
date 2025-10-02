# Store Requisition Workflow

## Purpose & Business Logic

`store.requisition` orchestrates internal requests for store items by employees. It enforces departmental approval, checker validation, store keeper fulfilment, and employee receipt acknowledgment while updating stock, generating issue vouchers, and maintaining user card assignments.

## User Flow

1. **Request creation** – employees create a requisition (auto-generated sequence) and add `store.requisition.line` items with desired products and quantities.
2. **Submit to manager** – *Make Request* notifies the department manager and moves the record to `requested`.
3. **Department approval** – managers approve (`dept_approved`) or refuse via a wizard that captures justification; approval alerts checker users.
4. **Checker validation** – designated checkers approve (`checker_approved`) or refuse. Approval timestamps the checker and notifies store keepers.
5. **Store keeper decision** – store keepers verify stock (including serial assignments) and approve (`store_approved`) or refuse via wizard.
6. **Issue voucher & delivery** – when the employee confirms receipt (`action_received`), the system generates a `good.issue.voucher.cost`, creates outbound pickings, moves stock, and populates user card lines flagged as user-card items.
7. **Exception handling** – any refusal state records reasons and allows resetting to draft for corrections when permitted.

## Key Fields & Configurations

- **`state`** – `draft`, `requested`, `dept_approved`, `checker_approved`, `store_approved`, `received`, with refusal states for each reviewer.
- **`requisition_line_ids`** – line model storing quantities, UoM, availability, serial info, and price totals.
- **`serial_line_ids`** – One2many to capture exact serial/lot numbers for serialized products; requirement enforced before store approval.
- **`available`** – computed on-hand quantity shown conditionally via configuration parameter `store.show_available_stock_on_requisition`.
- **`issue_voucher_id`** – link to the automatically generated good issue voucher once the employee receives goods.
- **Notifications** – triggered via `custom.notification` to managers, checkers, store keepers, and employees throughout the workflow.

## Dependencies

- **`hr`** – derives employee, department, manager, and checker identities.
- **`stock`** – validates availability, handles serial selection, creates pickings and move lines.
- **`good.issue.voucher.cost`** – receives auto-generated voucher and line items.
- **`user.card`** – updated when items flagged as card products are delivered.
- **`custom.notification`** – required for alert propagation.

## Example Use Cases

- Staff requesting IT peripherals or PPE from central stores.
- Engineers requesting serialized tools that need precise tracking.
- Department-wide replenishment requests that require budgeting approval from checkers.

## Edge Cases & Limitations

- Product quantity must not exceed on-hand stock; validations force purchase requests instead.
- Serialized products require selecting exactly one serial per unit; mismatched counts block store approval.
- Checker and store keeper groups must be configured; missing assignments prevent approval actions.
- Resetting to draft clears refusal reasons but does not automatically restock any delivered items; cancellations should happen before delivery.
