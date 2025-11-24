# -*- coding: utf-8 -*-
import json
import base64
from odoo import http
from odoo.http import request
from odoo.addons.website.controllers.form import WebsiteForm


class HelpdeskWebsiteForm(WebsiteForm):

    def _get_prefill_values(self):
        prefill = {}
        for field in ('phone', 'any_desk_address', 'kit_number',
                      'location_id', 'customer_name', 'email_from'):
            val = request.httprequest.args.get(field)
            if val:
                prefill[field] = val

        ticket_id = request.session.get('last_ticket_id')
        if ticket_id:
            ticket = request.env['ticket.helpdesk'].sudo().browse(ticket_id)
            if ticket.exists():
                prefill.update({
                    'phone'           : ticket.phone or '',
                    'any_desk_address': ticket.any_desk_address or '',
                    'kit_number'      : ticket.kit_number or '',
                    'location_id'     : str(ticket.location_id.id) if ticket.location_id else '',
                    'customer_name'   : ticket.customer_name or '',
                    'email_from'      : ticket.email or '',
                })
        return prefill

    @http.route('/helpdesk_ticket', type='http', auth='public', website=True, sitemap=True)
    def helpdesk_ticket_page(self, **kw):
        prefill = self._get_prefill_values()  # Call once

        values = {
            'prefill': prefill,
            'locations': request.env['helpdesk.location'].sudo().search([]),
            'types': request.env['ticket.type'].sudo().search([]),
            'kit_types': request.env['kit.type'].sudo().search([]),
            'categories': request.env['helpdesk.category'].sudo().search([('website_published', '=', True)]),
        }

        return request.render('odoo_website_helpdesk.ticket_form', values)


class WebsiteFormInherit(WebsiteForm):
    def _handle_website_form(self, model_name, **kwargs):
        if model_name == 'ticket.helpdesk':
            lowest_stage = request.env['ticket.stage'].sudo().search([], order='sequence asc', limit=1)
            if not lowest_stage:
                return json.dumps({'error': "No stage found."})

            if request.env.user.id != request.env.ref('base.public_user').id:
                partner = request.env.user.partner_id
            else:
                email = kwargs.get('email_from') or kwargs.get('email')
                partner = request.env['res.partner'].sudo().search([('email', '=', email)], limit=1)
                if not partner:
                    partner = request.env['res.partner'].sudo().create({
                        'name': kwargs.get('customer_name') or email,
                        'email': email,
                        'phone': kwargs.get('phone'),
                    })

            product_ids = []
            if kwargs.get('product'):
                try:
                    product_ids = [int(x) for x in kwargs.get('product').split(',') if x]
                except:
                    pass

            rec_val = {
                'customer_id': partner.id,
                'customer_name': kwargs.get('customer_name'),
                'subject': kwargs.get('subject'),
                'description': kwargs.get('description'),
                'email': kwargs.get('email_from') or kwargs.get('email'),
                'phone': kwargs.get('phone'),
                'priority': kwargs.get('priority'),
                'product_ids': [(6, 0, product_ids)],
                'stage_id': lowest_stage.id,
                'ticket_type_id': kwargs.get('ticket_type_id'),
                'category_id': kwargs.get('category_id'),
                'location_id': kwargs.get('location_id'),
                'kit_type_id': kwargs.get('kit_type_id'),
                'any_desk_address': kwargs.get('any_desk_address'),
                'kit_number': kwargs.get('kit_number'),
                'severity': kwargs.get('severity', 'medium'),
            }

            # Supervisor Logic: Assign to Logistic Personnel
            if request.env.user.has_group('odoo_website_helpdesk.helpdesk_user'):
                logistics_group = request.env.ref('odoo_website_helpdesk.helpdesk_logistics_personnel', raise_if_not_found=False)
                # Use sudo to ensure we can read the group's users
                if logistics_group and logistics_group.sudo().users:
                    rec_val['assigned_user_id'] = logistics_group.sudo().users[0].id
                
                # Ensure email/phone are set from the supervisor if not in kwargs (though form doesn't have them)
                if not rec_val.get('email'):
                    rec_val['email'] = request.env.user.partner_id.email
                if not rec_val.get('phone'):
                    rec_val['phone'] = request.env.user.partner_id.phone

            ticket = request.env['ticket.helpdesk'].sudo().create(rec_val)

            request.session['last_ticket_id'] = ticket.id
            request.session['ticket_id'] = ticket.id
            request.session['ticket_number'] = ticket.name

            attachment_index = 0
            while f"ticket_attachment[0][{attachment_index}]" in kwargs:
                key = f"ticket_attachment[0][{attachment_index}]"
                attachment = kwargs[key]
                request.env['ir.attachment'].sudo().create({
                    'name': attachment.filename,
                    'datas': base64.encodebytes(attachment.read()),
                    'res_model': 'ticket.helpdesk',
                    'res_id': ticket.id,
                    'type': 'binary',
                })
                attachment_index += 1

            return json.dumps({'id': ticket.id})

        return super()._handle_website_form(model_name, **kwargs)