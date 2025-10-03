# Goods Receiving Note (Manufacturing)

## Purpose & Business Logic

`mfc.good.recieving.note` captures goods received from internal manufacturing or fabrication cells. Records are generated from upstream processes and are read-only snapshots that summarize what has been received, who acknowledged it, and in which quantities.

## User Flow

1. **Record creation** – the manufacturing workflow creates a GRN with a frozen name, description, `recieved_by_id`, and date.
2. **Line review** – store staff review `material.inspection.line.grn.mfc` entries that list product, quantity, and dimensional metrics (thickness, width, length, etc.).
3. **Decision** – approving or rejecting changes the state and notifies purchase users for visibility.
4. **Stock update** – the optional *Update Stock* action increments on-hand quantities in the default stock location (`stock.stock_location_stock`).

## Key Fields & Configurations

- **`recieved_by_id`** – partner who acknowledged the receipt; the field is required and read-only after creation.
- **`material_inspection_line_ids`** – read-only lines including dimensional attributes and UoMs per measurement type.
- **`source`** – indicates the origin (defaults to "Manufacturing").

## Dependencies

- **`stock.quant`** – `_update_available_quantity` increments internal stock when *Update Stock* runs.
- **`purchase`** – approval/rejection notifications target purchase users for audit purposes.
- **`custom.notification`** – optional notifications leverage this module if configured elsewhere.

## Example Use Cases

- Recording output from fabrication work centers delivered to the central store.
- Providing a traceable document for manufacturing returns that feed into valuation or costing.

## Edge Cases & Limitations

- All core fields are readonly post-creation; corrections require a new GRN or developer intervention.
- Dimensional UoM fields depend on correctly categorized `uom.uom` records; missing categories limit dropdown values.
- Stock updates always target the warehouse stock location; multi-location manufacturing receipts require customization.
