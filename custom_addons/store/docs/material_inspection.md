# Material Inspection Workflow

## Purpose & Business Logic

`material.inspection` manages quality checks for incoming materials before they are accepted into inventory. It records per-line pass/fail criteria, enforces inspector accountability, and automatically spawns a purchase goods receiving note when inspections are approved.

## User Flow

1. **Draft inspection** – create a record with description, optional inspector, and requested date; add `material.inspection.line` entries for each product batch.
2. **Populate line metrics** – specify quantities, approval counts, overage/shortage/spec differences, and capture descriptive notes.
3. **Approve or reject** – inspectors must set `inspection_date` and `inspector_id` before approval. Approved inspections notify purchase users and create a `purchase.good.recieving.note` populated with pass/fail data; rejection requires a description and notifies stakeholders.
4. **Follow-up** – store staff use the generated GRN for inventory adjustments; rejected inspections can be edited and resubmitted.

## Key Fields & Configurations

- **`state`** – transitions between `draft`, `approved`, and `rejected` control UI permissions.
- **`material_inspection_line_ids`** – child lines containing quantity metrics and computed pass/fail results.
- **`quantity_approval` / `quantity_rejection`** – acceptance math ensures rejected quantity equals total minus approved amount.
- **`result`** – derived from overage/shortage/spec difference checkboxes; drives badge colors in the UI.

## Dependencies

- **`purchase.good.recieving.note`** – approval creates downstream GRN records and `material.inspection.line.grn` entries.
- **`custom.notification`** – used to broadcast approval or rejection outcomes to purchase users.
- **`product.product`** – supplies pricing information to compute line totals.

## Example Use Cases

- Inspecting supplier deliveries for quantity discrepancies before booking them into stock.
- Recording QA results for materials returning from subcontractors.

## Edge Cases & Limitations

- Negative quantities or approvals trigger validation errors; ensure data imports respect validation constraints.
- Approval is blocked if any line resolves to `fail` based on inspection criteria.
- Generated GRNs are independent records; deleting or editing them does not retroactively change the inspection results.
