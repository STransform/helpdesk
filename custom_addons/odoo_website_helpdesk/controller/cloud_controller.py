# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
import base64
from datetime import datetime

class CloudHelpdeskController(http.Controller):

    @http.route('/helpdesk/select_type', type='http', auth='user', website=True)
    def select_type(self, **kw):
        return request.render("odoo_website_helpdesk.support_type_selection", {})

    @http.route('/helpdesk/cloud', type='http', auth='user', website=True)
    def cloud_form(self, **kw):
        user = request.env.user
        partner = user.partner_id

        values = {
            'user_id': user,
            'partner': partner,
            'customer_name': partner.name or '',
            'email': partner.email or '',
            'phone': partner.phone or '',
            'company_name': partner.company_name or '',
            'project_name': partner.company_name or '',  # ←company_name as fallback
            'tenant_id': partner.tenant_id or '',      
        }
        return request.render("odoo_website_helpdesk.cloud_ticket_form", values)

    @http.route('/helpdesk/cloud_submit', type='http', auth='user', website=True, methods=['POST'], csrf=True)
    def cloud_submit(self, **post):
        # Use raw form data (MultiDict) for proper multi-value handling
        form = request.httprequest.form
        files = request.httprequest.files
        
        issue_type = form.get('issue_type')

        # Base values
        vals = {
            'subject': form.get('subject'),
            'customer_name': form.get('customer_name'),
            'email': form.get('email'),
            'phone': form.get('phone'),
            'issue_type': issue_type,
            'severity': form.get('severity') or 'medium',
            'project_name': form.get('project_name'),
            'tenant_id': form.get('tenant_id'),
        }

        # Handle description based on issue type
        if issue_type == 'technical':
            vals['description'] = form.get('description')
        elif issue_type == 'financial':
            vals['description'] = form.get('billing_description') or "Financial issue submitted via website form."
            vals['billing_description'] = form.get('billing_description')
        elif issue_type == 'management':
            vals['description'] = form.get('management_reason') or "Management/escalation issue submitted via website form."
            vals['management_reason'] = form.get('management_reason')

        # Conditional fields - TECHNICAL
        if issue_type == 'technical':
            # Fix 1: affected_component is TEXT field (not Many2many), just store the string value
            vals.update({
                'affected_component': form.get('affected_component') or False,  # e.g., "vm", "storage"
                'instance_ids': form.get('instance_ids'),
                'error_logs': form.get('error_logs'),
                'issue_time': False,  # Will be set below
            })
            
            # Fix 2: Convert datetime-local format "2025-12-28T12:28" → Odoo "2025-12-28 12:28:00"
            issue_time_raw = form.get('issue_time')
            if issue_time_raw:
                try:
                    # Replace T with space and add seconds
                    issue_time_str = issue_time_raw.replace('T', ' ') + ':00'
                    vals['issue_time'] = issue_time_str
                except Exception:
                    vals['issue_time'] = False

        # Conditional fields - FINANCIAL
        elif issue_type == 'financial':
            vals.update({
                'invoice_id': form.get('invoice_id'),
                'billing_period': form.get('billing_period'),
            })

        # Conditional fields - MANAGEMENT
        elif issue_type == 'management':
            pass  # No additional fields needed

        # Partner logic
        if request.env.user._is_public():
            partner = request.env['res.partner'].sudo().search([('email', '=', vals['email'])], limit=1)
            if not partner:
                partner = request.env['res.partner'].sudo().create({
                    'name': vals['customer_name'],
                    'email': vals['email'],
                    'phone': vals.get('phone'),
                    'is_company': False,
                })
            vals['customer_id'] = partner.id
        else:
            vals['customer_id'] = request.env.user.partner_id.id
            vals['user_id'] = request.env.user.id

        # Create ticket
        ticket = request.env['ticket.helpdesk.cloud'].sudo().create(vals)

        # Handle attachments
        attachment_ids = []
        attachments = files.getlist('ticket_attachment')
        for file in attachments:
            if file and file.filename:
                try:
                    attachment = request.env['ir.attachment'].sudo().create({
                        'name': file.filename,
                        'datas': base64.encodebytes(file.read()),
                        'mimetype': file.content_type or 'application/octet-stream',
                        'res_model': 'ticket.helpdesk.cloud',
                        'res_id': ticket.id,
                        'public': True,
                    })
                    attachment_ids.append(attachment.id)
                except Exception as e:
                    # Log error but continue with other files
                    print(f"Failed to upload attachment {file.filename}: {e}")

        if attachment_ids:
            ticket.sudo().write({'attachment_ids': [(6, 0, attachment_ids)]})

        # Render success page
        return request.render("odoo_website_helpdesk.cloud_ticket_submitted", {
            'ticket': ticket,
            'ticket_id': ticket.name or ticket.id,
        })