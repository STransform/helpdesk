# Asset Transfer Workflow

## Purpose & Business Logic

The asset transfer feature manages the controlled movement of company assets between employees or departments. It enforces a multi-step approval chain, triggers quality inspections when required, and updates employee-issued inventory (user cards) so that ownership and stock levels remain consistent across the organization.

## User Flow

1. **Initiate transfer** – the current asset holder creates a draft `store.asset.transfer` record, selects destination employee(s), and lists products/serials to move.
2. **Submit for approval** – the requestor uses *Submit* to send the transfer to their department manager (state `requested`).
3. **Department review** – the manager approves (`dept_approved`) or refuses via the refusal wizard. Approval notifies store keepers and unlocks inspection.
4. **Inspection (optional)** – the store team assigns an inspector and runs `action_store_inspect`, creating `store.quality.inspection` tasks for each line. Inspectors complete and submit their checklists, automatically moving the transfer to `inspections_done` when all reports are submitted.
5. **Store keeper decision** – store keepers approve (`store_approved`) or refuse. Approval records the date, notifies stakeholders, and prompts the destination employee to acknowledge receipt.
6. **Recipient acknowledgment** – the destination employee runs *Receive* to confirm delivery. Serialized and non-serialized lines are moved between user cards and the transfer closes in state `received`.
7. **Exception handling** – at any stage directors, store heads, or store keepers can refuse the request using dedicated wizards, capturing reasons for audit purposes.

## Key Fields & Configurations

- **`name`** – sequence-backed transfer reference (`store.asset.transfer`).
- **`source_employee_id` / `dest_employee_id`** – employees initiating and receiving the transfer; determine automatically linked user cards.
- **`line_ids`** (`store.asset.transfer.line`) – product, quantity, UoM, and optional serial per line; domain restricts products to those on the source user card.
- **`inspector_id`** – `res.users` assigned to perform quality checks before store approval.
- **`state`** – workflow tracker (`draft`, `requested`, `dept_approved`, `under_inspection`, `inspections_done`, `store_approved`, `received`, plus refusal states).
- **`quality_inspection_ids`** – one-to-many link to `store.quality.inspection` records generated during inspection.
- **`available_product_ids`** – computed Many2many restricting selectable products to the source employee’s user card holdings.
- **Security groups** – manager, store keeper, and destination employee permissions are enforced through group checks (`store.group_stock_keeper` et al.).

## Dependencies

- **`hr` / `hr.employee`** – employee, department, and manager relationships.
- **`user.card`** – used to derive available assets and to move serialized/non-serialized items on receipt.
- **`store.quality.inspection`** & checklist templates – create inspection tasks and determine completion.
- **`custom.notification`** – sends workflow alerts at each transition.
- **`stock`** – serial tracking and product data; optional adjustments for serialized lines.

## Example Use Cases

- Moving a laptop and accessories from an outgoing employee to a replacement hire.
- Transferring calibrated tools to a different department after project reassignment.
- Assigning shared lab equipment to a temporary custodian while preserving traceability.

## Edge Cases & Limitations

- Source and destination employees must differ; validation prevents self-transfers.
- Serialized products require selecting an existing serial from the source user card and enforce quantity = 1.
- Destination employees without an existing user card trigger automatic card creation; ensure related configuration allows it.
- Transfer cannot proceed without an assigned inspector when inspections are mandated (state `dept_approved`).
- Only the destination employee can mark the transfer as received; delegation is not currently supported.

