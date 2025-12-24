# -*- coding: utf-8 -*-
from odoo import http, _
from odoo.http import request
import base64

class CloudHelpdeskController(http.Controller):

    @http.route('/helpdesk/select_type', type='http', auth='public', website=True)
    def select_type(self, **kw):
        return request.render("odoo_website_helpdesk.support_type_selection", {})

    @http.route('/helpdesk/cloud', type='http', auth='public', website=True)
    def cloud_form(self, **kw):
        return request.render("odoo_website_helpdesk.cloud_ticket_form", {
            'user_id': request.env.user
        })

    @http.route('/helpdesk/cloud_submit', type='http', auth='public', website=True, methods=['POST'], csrf=True)
    def cloud_submit(self, **post):
        # Create ticket
        vals = {
            'subject': post.get('subject'),
            'description': post.get('description'),
            'customer_name': post.get('customer_name'),
            'email': post.get('email'),
            'phone': post.get('phone'),
            'cloud_service_type': post.get('cloud_service_type'),
            'issue_type': post.get('issue_type'),  # Required field for routing
           'severity': post.get('severity') or 'medium',
        }
        
        # Determine Partner
        if request.env.user.id != request.env.ref('base.public_user').id:
            vals['customer_id'] = request.env.user.partner_id.id
            vals['user_id'] = request.env.user.id # Set user_id if logged in
        else:
            # Check if email exists
            partner = request.env['res.partner'].sudo().search([('email', '=', vals['email'])], limit=1)
            if partner:
                vals['customer_id'] = partner.id
            else:
                 # Optional: Create partner or leave generic
                 pass

        # Create
        ticket = request.env['ticket.helpdesk.cloud'].sudo().create(vals)

        # Handle Attachments
        if 'ticket_attachment' in request.httprequest.files:
            for file_field in request.httprequest.files.getlist('ticket_attachment'):
                 if file_field and file_field.filename:
                    attachment = request.env['ir.attachment'].sudo().create({
                        'name': file_field.filename,
                        'datas': base64.encodebytes(file_field.read()),
                        'res_model': 'ticket.helpdesk.cloud',
                        'res_id': ticket.id,
                        'public': True,
                        'type': 'binary',
                    })
                    ticket.sudo().write({'attachment_ids': [(4, attachment.id)]})

        return request.render("odoo_website_helpdesk.cloud_ticket_submitted", {'ticket': ticket})
