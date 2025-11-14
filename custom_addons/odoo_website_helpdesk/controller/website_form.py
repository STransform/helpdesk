# -*- coding: utf-8 -*-
import json
import base64
from odoo import http
from odoo.http import request
from odoo.addons.website.controllers.form import WebsiteForm


class HelpdeskWebsiteForm(WebsiteForm):

    def _get_prefill_values(self):
        """Securely prefill form from last ticket of current user only."""
        prefill = {}
        ticket_id = request.session.get('last_ticket_id')
        if not ticket_id:
            return prefill

        # Only allow access to own ticket
        domain = [
            ('id', '=', ticket_id),
            '|',
            ('customer_id', '=', request.env.user.partner_id.id),
            ('create_uid', '=', request.env.user.id)
        ]
        ticket = request.env['ticket.helpdesk'].sudo().search(domain, limit=1)
        if ticket:
            prefill.update({
                'phone': ticket.phone or '',
                'any_desk_address': ticket.any_desk_address or '',
                'kit_number': ticket.kit_number or '',
                'location_id': str(ticket.location_id.id) if ticket.location_id else '',
                'customer_name': ticket.customer_name or '',
                'email_from': ticket.email or '',
            })
        return prefill

    @http.route('/helpdesk_ticket', type='http', auth='public', website=True, sitemap=True)
    def helpdesk_ticket_page(self, **kw):
        prefill = self._get_prefill_values()

        values = {
            'prefill': prefill,
            'locations': request.env['helpdesk.location'].sudo().search([]),
            'types': request.env['ticket.type'].sudo().search([]),
            'kit_types': request.env['kit.type'].sudo().search([]),
            'categories': request.env['helpdesk.category'].sudo().search([('website_published', '=', True)]),
        }
        return request.render('odoo_website_helpdesk.ticket_form', values)


class HelpdeskPortalController(http.Controller):

    @http.route('/my/tickets', type='http', auth='user', website=True)
    def portal_my_tickets(self, **kw):
        """Show user's own tickets in portal."""
        tickets = request.env['ticket.helpdesk'].search([
            ('customer_id', '=', request.env.user.partner_id.id)
        ], order='create_date desc')
        return request.render("odoo_website_helpdesk.portal_my_tickets", {
            'tickets': tickets,
            'page_name': 'my_tickets',
        })


class WebsiteFormInherit(WebsiteForm):

    def _handle_website_form(self, model_name, **kwargs):
        if model_name != 'ticket.helpdesk':
            return super()._handle_website_form(model_name, **kwargs)

        # === 1. Find lowest stage ===
        lowest_stage = request.env['ticket.stage'].sudo().search([], order='sequence asc', limit=1)
        if not lowest_stage:
            return json.dumps({'error': "No stage found."})

        # === 2. Get or create partner ===
        if request.env.user.id != request.env.ref('base.public_user').id:
            partner = request.env.user.partner_id
        else:
            email = kwargs.get('email_from') or kwargs.get('email')
            partner = request.env['res.partner'].sudo().search([('email', '=', email)], limit=1)
            if not partner:
                partner = request.env['res.partner'].sudo().create({
                    'name': kwargs.get('customer_name') or email or "Guest",
                    'email': email,
                    'phone': kwargs.get('phone'),
                })

            # === AUTO-ASSIGN PORTAL GROUP ===
            portal_group = request.env.ref('odoo_website_helpdesk.helpdesk_portal_user', raise_if_not_found=False)
            if portal_group and portal_group.id not in partner.mapped('groups_id').ids:
                partner.sudo().write({'groups_id': [(4, portal_group.id)]})

        # === 3. Parse products ===
        product_ids = []
        if kwargs.get('product'):
            try:
                product_ids = [int(x) for x in kwargs.get('product').split(',') if x.strip()]
            except:
                pass

        # === 4. Create ticket ===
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

        ticket = request.env['ticket.helpdesk'].sudo().create(rec_val)

        # === 5. Save to session ===
        request.session.update({
            'last_ticket_id': ticket.id,
            'ticket_id': ticket.id,
            'ticket_number': ticket.name,
        })

        # === 6. Handle attachments ===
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