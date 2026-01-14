# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
import base64
import logging

_logger = logging.getLogger(__name__)

class HardwareSupportController(http.Controller):

    @http.route('/helpdesk/hardware', type='http', auth="user", website=True, methods=['GET'])
    def hardware_support_form(self, **kw):
        # Optional: prefill logged-in user's partner
        partner = request.env.user.partner_id
        return request.render("odoo_website_helpdesk.hardware_support_ticket_form", {
            'partner': partner,
        })

    @http.route('/helpdesk/hardware/get_products', type='json', auth="user")
    def get_customer_products(self, customer_id=None):
        if not customer_id:
            return []

        try:
            customer_id = int(customer_id)
        except (ValueError, TypeError):
            return []

        domain = [
            ('order_id.partner_id', '=', customer_id),
            ('order_id.state', 'in', ['sale', 'done']),
            ('product_id.type', '=', 'product'),           # ← hardware = storable product
        ]

        lines = request.env['sale.order.line'].sudo().search(domain)
        products = lines.mapped('product_id')

        return [{
            'id': p.id,
            'name': p.display_name or p.name,
            'price': p.lst_price or 0.0
        } for p in products]

    @http.route('/helpdesk/hardware/submit', type='http', auth="user", website=True, methods=['POST'], csrf=True)
    def submit_hardware_ticket(self, **post):
        try:
            customer_id   = post.get('customer_id')
            issue_type    = post.get('issue_type')
            subject       = post.get('subject')
            description   = post.get('description')
            product_ids   = request.httprequest.form.getlist('product_ids')

            if not all([customer_id, issue_type, subject, description]):
                return request.redirect('/helpdesk/hardware?error=missing_fields')

            vals = {
                'customer_id':      int(customer_id),
                'issue_type':       issue_type,
                'subject':          subject,
                'description':      description,
                'hardware_product_ids': [(6, 0, [int(pid) for pid in product_ids if pid.isdigit()])],
            }

            # Optional: set default stage
            draft_stage = request.env.ref('odoo_website_helpdesk.stage_draft', raise_if_not_found=False)
            if draft_stage:
                vals['stage_id'] = draft_stage.id

            ticket = request.env['ticket.helpdesk.hardware'].sudo().create(vals)

            # Handle attachments
            for file in request.httprequest.files.getlist('attachment'):
                if file.filename:
                    request.env['ir.attachment'].sudo().create({
                        'name':         file.filename,
                        'datas':        base64.b64encode(file.read()),
                        'mimetype':     file.content_type,
                        'res_model':    'ticket.helpdesk.hardware',
                        'res_id':       ticket.id,
                    })

            # Optional: success page or redirect
            return request.redirect(f"/my/tickets?success=hardware&ticket={ticket.name or ticket.id}")

        except Exception as e:
            _logger.exception("Hardware ticket submission failed")
            return request.redirect('/helpdesk/hardware?error=server_error')