-- SQL Script to fix cached view issue
-- This will delete the problematic cached views so Odoo can recreate them

-- Delete the Supervisor Ticket Prefill view that's causing the error
DELETE FROM ir_ui_view 
WHERE name = 'Supervisor Ticket Prefill' 
   OR key = 'odoo_website_helpdesk.supervisor_ticket_form_prefill';

-- Also delete any related inherited views that might reference logistic_phone
DELETE FROM ir_ui_view 
WHERE name LIKE '%Supervisor Ticket%' 
  AND inherit_id IS NOT NULL;

-- Clear any view cache
DELETE FROM ir_ui_view 
WHERE model IS NULL 
  AND type = 'qweb' 
  AND (name LIKE '%prefill%' OR key LIKE '%prefill%');

-- Commit the changes
COMMIT;

-- Check what was deleted (optional)
SELECT 'Views deleted successfully. Restart Odoo now.' AS status;
