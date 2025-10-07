# Gate Pass Management

## Purpose & Business Logic

The gate pass workflow controls the release of materials or finished goods leaving company premises. It links optional sales invoices, produces outbound stock pickings, and enforces approvals by store heads so that dispatches are properly authorized and traceable.

## User Flow

1. **Draft request** – a store keeper creates `maintain.item.gate.pass`, filling vehicle, driver, contact details, and optional sales invoice references.
2. **Populate lines** – selecting a posted cash or credit invoice auto-loads its product lines; manual edits are allowed before submission.
3. **Submit for approval** – the request transitions to `pending`, notifying store heads via `custom.notification`.
4. **Store head decision** – the store head approves, generating an outbound `stock.picking` with moves for each product, or rejects via the refusal wizard capturing a reason.
5. **Picking validation** – approval automatically confirms, assigns, and validates the picking, setting delivered quantities without manual availability checks.
6. **Post-delivery** – notifications go to store keepers and the requestor; refused gate passes can be reset to draft by a store keeper to retry after corrections.

## Key Fields & Configurations

- **`name`** – auto-incremented reference formatted `OSPM####`.
- **`state_by_store_head`** – workflow status (`draft`, `pending`, `approved`, `refused`).
- **`credit_sale` / `cash_sale`** – optional posted invoices whose lines seed gate pass items.
- **`line_ids`** (`maintain.item.gate.pass.line`) – product, quantity, UoM, unit price, and computed totals.
- **Vehicle identifiers** – `plate_region_num`, `plate_region_code`, and `plate_number` with format validation.
- **`source_location_id`** – origin stock location used for generated pickings.
- **`picking_id`** – link to the outbound delivery created on approval.

## Dependencies

- **`stock`** – creates and validates outbound pickings and stock moves.
- **`account.move`** – optional linkage to posted invoices, guaranteeing financial traceability.
- **`custom.notification`** – pushes alerts to store heads and requestors.
- **Security groups** – store heads (`store.group_store_head`) and stock keepers (`store.group_stock_keeper`) control approvals and resets.

## Example Use Cases

- Dispatching customer orders collected from the warehouse with linked VAT invoices.
- Releasing repaired equipment back to vendors using manual gate pass lines.
- Allowing temporary material movements that need driver and vehicle logging.

## Edge Cases & Limitations

- Telephone and plate number fields enforce strict formatting (10-digit phone, 5-digit numeric plate suffix).
- Only stockable products (`type = 'product'`) are permitted on lines; services raise validation errors.
- Approval requires a configured outgoing picking type; missing warehouse configuration blocks validation.
- Invoice selection is mutually exclusive and the last chosen invoice governs auto-filled lines and displayed invoice numbers.
