-- SQL script to force reload the portal_my_tickets template
-- Run this in your Odoo database

-- Delete the cached view
DELETE FROM ir_ui_view 
WHERE name = 'My Tickets' 
  AND key = 'odoo_website_helpdesk.portal_my_tickets';

-- Delete any inherited views
DELETE FROM ir_ui_view 
WHERE inherit_id IN (
  SELECT id FROM ir_ui_view 
  WHERE key = 'odoo_website_helpdesk.portal_my_tickets'
);
