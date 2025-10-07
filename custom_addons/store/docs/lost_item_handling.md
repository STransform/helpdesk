# Lost Item Handling

## Purpose & Business Logic

The `lost.items.handle` model finalizes restitution for approved lost item incidents. It enforces the decision made during lost item reporting (replacement, payment, salary deduction, or tolerance), validates supporting documents, keeps user cards in sync, and notifies the responsible parties until closure.

## User Flow

1. **Receive record** – created automatically from an approved `lost.items` case with prefilled employee, manager, and loss details in `draft`.
2. **Choose handling method** – store users select one of the available methods and confirm *Choose Method*, moving the record to `processing` and notifying the employee.
3. **Upload evidence / configure method** – depending on the choice, users attach proofs, set payment amounts, pick a replacement option, or record a tolerance reason; missing requirements block progress.
4. **Process handling** – clicking *Process Handling* validates inputs, updates the employee’s `user.card` when applicable, and routes the record to `in_progress` while alerting the manager.
5. **Approve** – store keepers (group `store.group_stock_keeper`) confirm the handling; additional validations run (e.g., proof present, reason provided), state transitions to `approved`, and participants receive a final notification.
6. **Cancel / return** – before approval, records can be cancelled; store keepers may later return a cancellation to `processing` to resume the workflow.

## Key Fields & Configurations

- **`handling_method`** – selection of `replace`, `payment`, `deduct_from_salary`, or `no_action`; mandatory before processing.
- **`replace_option`** – when replacing, distinguishes employee self-purchase vs company purchase (latter currently disabled via validation).
- **`attachment_ids`** – proof of payment/deduction documents limited to PDF or JPEG/PNG images.
- **`payment_amount`** – required for monetary settlements; combined with attachments for validation.
- **`tolerate_reason`** – justification required when no action is taken.
- **`lost_item_handle_line_ids`** – detailed lines carrying product, quantity, UoM, and priced totals used for restitution calculations.
- **`total_amount`** – computed helper summing line totals for reference.
- **`lost_item_count`** – on-the-fly metric counting other incidents for the employee to inform decision-making.
- **`state`** – lifecycle stages: `draft`, `processing`, `in_progress`, `approved`, `cancelled`.

## Dependencies

- **`lost.items`** – source record providing context, lines, and selected handling decision.
- **`hr`** – supplies employees, departments, and managers displayed on the handling record.
- **`user.card`** – asset assignment ledger reduced automatically for payment, salary deduction, or tolerated losses (and after self-replacement approval).
- **`custom.notification`** – channels alerts to employees, managers, and keepers at every transition.
- **Security** – approval and cancellation rollback actions require membership in `store.group_stock_keeper`.

## Example Use Cases

- Deducting the cost of a lost tool from payroll after uploading HR-approved deduction proof.
- Clearing a lost asset by inspecting the employee-provided replacement and updating their assignment card.
- Recording a tolerated low-value loss with justification for future audits while keeping managers informed.

## Edge Cases & Validations

- Missing required attachments or amounts for payment/deduction paths raise validation errors before processing or approval.
- Selecting the *buy from company* replacement option is blocked until the feature is enabled, preventing incomplete procurement flows.
- Tolerated losses require a reason; absence prevents both processing and approval.
- Approved records cannot be cancelled, preserving the audit trail.
- User card reductions remove product lines when quantities reach zero to keep assignments tidy.

## Automation & Notifications

- A scheduled action `_cron_send_payment_reminders` sends weekly reminders for payment-based cases lingering in `draft`, `processing`, or `in_progress` without recent follow-up.
- Every state transition triggers targeted notifications so employees, managers, and store keepers stay aligned on required actions.
