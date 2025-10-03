# Goods Receiving Note (Purchase)

## Purpose & Business Logic

`purchase.good.recieving.note` records inspection outcomes for purchased goods before they are added to stock. It captures inspector results, aggregates line costs, and provides an optional *Update Stock* action that both adjusts product standard prices and increases on-hand quantities at chosen locations.

## User Flow

1. **Create GRN** – inspectors or store staff create a record with a name, inspector, inspection date, and optional source reference.
2. **Add inspection lines** – each `material.inspection.line.grn` logs product, quantity, unit price, computed total, location, and pass/fail status.
3. **Record inspection decision** – use *Approve* or *Reject* to mark the overall outcome and broadcast notifications to purchase users.
4. **Adjust inventory** – when satisfied, trigger *Update Stock* to adjust stock quants and revalue product standard price based on weighted averages per location.
5. **Audit trail** – flags (`is_updated`, `line.is_updated`) prevent duplicate stock updates and provide traceability.

## Key Fields & Configurations

- **`inspector_id`** – `res.partner` responsible for the inspection.
- **`inspection_date`** – date the goods were checked; required for approval.
- **`material_inspection_line_ids`** – detail lines including quantity, UoM, cost, location, and computed status badges.
- **`is_updated`** – Boolean flag to indicate that inventory adjustments have been executed.
- **`location_id`** (line level) – target internal location for the stock increment.

## Dependencies

- **`stock.quant`** – `_get_available_quantity` and `_update_available_quantity` used for valuation and on-hand adjustments.
- **`product.product`** – standard price is recalculated using weighted averages.
- **`purchase`** – notifications target the purchase user group for follow-up actions.
- **`custom.notification`** – dispatches alerts after approval or rejection.

## Example Use Cases

- Recording inspection results for inbound supplier deliveries before goods are released to inventory.
- Adjusting inventory when quality control measures release batches that were on hold.
- Capturing inspection notes and per-line verdicts during routine audits.

## Edge Cases & Limitations

- *Update Stock* requires valid internal locations on every line; missing or multiple locations raise user errors.
- Weighted cost recalculation divides by `(current_qty + received_qty)`; receiving zero quantity or combining with zero available stock may reset the standard price to zero.
- Re-running *Update Stock* is blocked via the `is_updated` flag; manual overrides need direct database intervention.
- Notifications require the custom `custom.notification` model; ensure the dependency module is installed.
