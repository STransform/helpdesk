# Good Issue Voucher

## Purpose & Business Logic

`good.issue.voucher.cost` documents items issued from stores to employees, providing a financial bridge between stock movements and accounting. The voucher aggregates products, costs, approval metadata, and supports generating balanced journal entries based on product configuration.

## User Flow

1. **Automatic creation** – receiving a store requisition triggers voucher creation with populated employee, department, reason, and approval metadata.
2. **Review lines** – `good.issue.voucher.cost.line` entries include product, quantity, unit cost (taken from standard price), and computed totals.
3. **Generate journal template** – cost accountants run *Generate Journal Template* to produce debit/credit pairs based on each product’s configured cost of goods sold and inventory accounts.
4. **Post journal entry** – once balanced, accountants use *Post Journal Entries* to create and post an `account.move`, linking it back to the voucher.
5. **Audit** – posted vouchers become read-only (`is_editable` false) and retain references to the requisition and journal entry for traceability.

## Key Fields & Configurations

- **`journal_template_line_ids`** – staging lines storing debit/credit suggestions before posting.
- **`journal_entry_id`** – the posted move referencing the accounting journal (configured via `cost_of_accounting.journal_grn_materials`).
- **`issue_voucher_cost_line_ids`** – immutable lines populated from requisitions, capturing quantities and unit costs.
- **`employee_id`, `checker_id`, `store_keeper_id`** – maintain approval history.

## Dependencies

- **`account`** – requires configured journal and product accounts for COGS and inventory.
- **`store.group_cost_Accountant`** – governs who can generate templates and post journals.
- **`store.requisition`** – vouchers are typically created from requisitions upon receipt.
- **`custom.notification`** – notifies cost accountants on voucher creation.

## Example Use Cases

- Issuing laptops and accessories to new employees while ensuring accounting entries book the expense and reduce inventory.
- Recording consumables issued to field teams and posting summarized monthly journals.

## Edge Cases & Limitations

- Posting is blocked if debit and credit totals differ by more than 0.01; adjust product accounts or amounts before retrying.
- Products lacking configured COGS or inventory accounts raise user errors during template generation.
- Once a journal entry exists the voucher becomes read-only; corrections require reversing the move and regenerating lines.
