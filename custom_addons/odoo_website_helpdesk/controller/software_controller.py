# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
import base64

class SoftwareHelpdeskController(http.Controller):

    @http.route('/helpdesk/software', type='http', auth='user', website=True)
    def software_form(self, **kw):
        user = request.env.user
        partner = user.partner_id
        
        values = {
            'user_id': user,
            'partner': partner,
            'company_name': partner.company_name,
            'project_type': partner.project_type,
            'project_module_names': partner.project_module_names,
        }
        return request.render("odoo_website_helpdesk.software_ticket_form", values)

    @http.route('/helpdesk/software_submit', type='http', auth='user', website=True, methods=['POST'], csrf=True)
    def software_submit(self, **post):
        form = request.httprequest.form
        files = request.httprequest.files
        user = request.env.user
        partner = user.partner_id

        # Mandatory Project Type check (though likely prefilled)
        project_type = form.get('project_type') or partner.project_type

        vals = {
            'subject': form.get('subject'),
            'description': form.get('description'),
            'priority': form.get('priority') or '0',
            'customer_id': partner.id,
            'customer_name': form.get('customer_name') or partner.name,
            'email': form.get('email') or partner.email,
            'phone': form.get('phone') or partner.phone,
            'company_name': form.get('company_name') or partner.company_name,
            'project_type': project_type,
            'project_module_names': form.get('project_module_names') or partner.project_module_names,
            'stage_id': request.env.ref('odoo_website_helpdesk.stage_draft').id,
        }

        # Create Ticket
        ticket = request.env['ticket.helpdesk.software'].sudo().create(vals)

        # Handle Attachments
        attachment_ids = []
        attachments = files.getlist('ticket_attachment')
        for file in attachments:
            if file and file.filename:
                try:
                    attachment = request.env['ir.attachment'].sudo().create({
                        'name': file.filename,
                        'datas': base64.encodebytes(file.read()),
                        'mimetype': file.content_type or 'application/octet-stream',
                        'res_model': 'ticket.helpdesk.software',
                        'res_id': ticket.id,
                        'public': True,
                    })
                    attachment_ids.append(attachment.id)
                except Exception:
                    pass
        
        if attachment_ids:
            ticket.sudo().write({'attachment_ids': [(6, 0, attachment_ids)]})

        return request.render("odoo_website_helpdesk.software_ticket_submitted", {
            'ticket': ticket,
            'ticket_id': ticket.name,
        })
