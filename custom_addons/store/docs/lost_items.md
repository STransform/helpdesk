# Lost Item Reporting

## Purpose & Business Logic

The `lost.items` model records incidents where employees misplace or damage assigned assets. It gathers supporting evidence, tracks managerial and executive approvals, calculates restitution, and automatically passes approved cases to the lost item handling workflow.

## User Flow

1. **Report incident** – employees submit a lost item record with affected products, quantities, reason, and attachments while still in `draft`.
2. **Submit for review** – using *Make Request* sends the record to the manager and changes the state to `requested`.
3. **Department decision** – managers approve (`dept_approved`) after adding comments or refuse with a recorded reason; approvals notify DCEO users.
4. **Executive decision** – DCEOs set `dceo_decision`, optionally upload supporting documents, and approve (`dceo_approved`) or refuse.
5. **Final approval** – once DCEO-approved, store keepers issue overall approval (`approved`), triggering creation of a `lost.items.handle` record with per-line details.
6. **Refusals** – any stage can refuse, logging rationale and notifying the employee and relevant groups.

## Key Fields & Configurations

- **`lost_item_line_ids`** – detail lines storing product, quantity lost, UoM, serial number, and computed price.
- **`category`** – classifies fixed vs non-fixed assets for reporting.
- **`dceo_decision`** – governs how restitution will be handled by the downstream handling record.
- **Attachments** – both employee and DCEO attachments validate MIME type and size (<= 5 MB).
- **`lost_item_handle_id`** – link to the generated handling record once the case is fully approved.

## Dependencies

- **`hr`** – supplies employee, department, and manager relationships.
- **`user.card`** – line domains ensure only products assigned to the employee can be reported as lost.
- **`lost.items.handle`** – receives auto-generated handling record for restitution processing.
- **`custom.notification`** – distributes alerts to managers, executives, and store keepers.

## Example Use Cases

- Recording a lost laptop with supporting photos for managerial review.
- Documenting damaged specialized tools requiring replacement or payroll deductions.

## Edge Cases & Limitations

- Employees without user cards cannot submit losses; they must have assets recorded on a card.
- DCEO payment decisions without `payment_amount` raise validation errors.
- Quantity validations ensure reported losses do not exceed user card availability; serialized items require specifying the exact serial.
- Approved records cannot be deleted; they maintain a compliance trail.
