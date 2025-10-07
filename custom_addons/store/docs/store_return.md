# Store Return Workflow

## Purpose & Business Logic

`store.return` governs the process for employees returning company-issued items. It ensures department approval, schedules quality inspections, and updates both user cards and warehouse stock when items are received back into inventory.

## User Flow

1. **Draft return** – the employee creates a return record (auto sequence) and lists products/serials to return via `store.return.line` entries.
2. **Submit for approval** – *Request* notifies the manager and moves the record to `requested`.
3. **Department review** – managers approve (`department_approved`) or refuse via wizard; approval alerts store keepers to assign inspections.
4. **Inspection assignment** – store keepers set an inspector and run *Store Inspect*, generating `store.quality.inspection` tasks per line and moving the state to `under_inspection`.
5. **Quality completion** – inspectors submit reports; once all related inspections reach `submitted`, the return moves to `inspections_done`.
6. **Store receipt** – store keepers approve (`store_received`) which removes items from user cards, increases warehouse stock, and notifies employees. Alternate flows allow inspectors to directly approve and receive when empowered (`action_inspector_approve`).
7. **Exception handling** – refusals capture reasons at department, inspector, or store stages; wizards support rejection and reset flows.

## Key Fields & Configurations

- **`state`** – tracks `draft`, `requested`, `department_approved`, `under_inspection`, `inspections_done`, `store_received`, etc.
- **`return_line_ids`** – lines include quantities, UoM, serial numbers (via `user.card.product.line`), and computed availability from the employee’s user card.
- **`inspector_id`** – assigned user responsible for inspections; required before `action_store_inspect`.
- **`inspection_count`** – computed to give quick visibility into outstanding inspections.
- **`allowed_product_ids`** – limits selectable products to those currently on the employee’s user card.

## Dependencies

- **`user.card`** – supplies available quantities/serials and is adjusted when returns are received.
- **`store.quality.inspection`** – created for each return line to capture inspection results.
- **`stock.quant`** – used to increase on-hand quantities when returns are accepted.
- **`custom.notification`** – notifies managers, inspectors, store keepers, and employees.

## Example Use Cases

- Off-boarding employees returning assigned laptops and tools.
- Returning defective equipment for repair while ensuring stock levels reflect the incoming items.

## Edge Cases & Limitations

- Serialized products enforce quantity = 1 and require selecting an exact serial from the user card.
- Without configured quality checklist templates the store inspection step will raise an error; ensure templates exist per product.
- `action_store_inspect` only works from `department_approved` state and with an assigned inspector.
- `allowed_product_ids` is derived from user cards; employees without cards cannot submit returns until their card is created.
