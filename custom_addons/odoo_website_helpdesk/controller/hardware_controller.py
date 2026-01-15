# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
import base64
import logging

_logger = logging.getLogger(__name__)

class HardwareSupportController(http.Controller):

    @http.route('/helpdesk/hardware', type='http', auth="user", website=True, methods=['GET'])
    def hardware_form(self, **kw):
        # Optional: prefill logged-in user's partner
        partner = request.env.user.partner_id
        
        # Fetch customers who have purchased items (Sales Orders in 'sale' or 'done' state)
        sale_orders = request.env['sale.order'].sudo().search([
            ('state', 'in', ['sale', 'done'])
        ])
        # Get unique partners from these orders
        customers = sale_orders.mapped('partner_id')
        
        return request.render("odoo_website_helpdesk.hardware_support_ticket_form", {
            'partner': partner,
            'customers': customers,
        })

    @http.route('/helpdesk/hardware/get_products', type='json', auth="user")
    def get_customer_products(self, customer_id=None):
        _logger.info("get_products | customer=%s | user=%s", customer_id, request.env.user.id)

        if not customer_id:
            _logger.warning("No customer_id provided")
            return []

        try:
            customer_id = int(customer_id)
        except Exception as e:
            _logger.warning("Invalid customer_id: %s, error: %s", customer_id, str(e))
            return []

        # Log the search for sale orders
        sale_orders = request.env['sale.order'].sudo().search([
            ('partner_id', '=', customer_id),
            ('state', 'in', ['sale', 'done']),
        ])
        _logger.info("Found %d sale orders for customer %s", len(sale_orders), customer_id)

        lines = request.env['sale.order.line'].sudo().search([
            ('order_id.partner_id', '=', customer_id),
            ('order_id.state', 'in', ['sale', 'done']),
            ('product_id.type', 'in', ['product', 'consu']),  # ← filter to relevant products
        ])

        if not lines:
            _logger.info("No sale lines found for partner %s", customer_id)
            return []

        _logger.info("Found %d sale order lines for customer %s", len(lines), customer_id)

        # Unique products + most recent / highest price or average – here we take last price_unit
        product_map = {}
        for line in lines.sorted('create_date', reverse=True):  # recent first
            pid = line.product_id.id
            if pid not in product_map:
                product_map[pid] = {
                    'id': pid,
                    'name': line.product_id.display_name,
                    'price': line.price_unit,
                    'serial': '',  # ← add real serial logic later if needed
                }

        result = list(product_map.values())
        _logger.info("Returning %d unique products for customer %s: %s", len(result), customer_id, result)
        return result

    @http.route('/helpdesk/hardware/submit', type='http', auth="user", website=True, methods=['POST'], csrf=True)
    def submit_hardware_ticket(self, **post):
        try:
            customer_id   = post.get('customer_id')
            issue_type    = post.get('issue_type')
            subject       = post.get('subject')
            description   = post.get('description')
            customer_name = post.get('customer_name')
            email         = post.get('email')
            phone         = post.get('phone')
            product_ids   = request.httprequest.form.getlist('product_ids')

            if not all([customer_id, issue_type, subject, description]):
                return request.redirect('/helpdesk/hardware?error=missing_fields')

            vals = {
                'customer_id':      int(customer_id),
                'customer_name':    customer_name,
                'email':            email,
                'phone':            phone,
                'issue_type':       issue_type,
                'subject':          subject,
                'description':      description,
                'hardware_product_ids': [(6, 0, [int(pid) for pid in product_ids if pid.isdigit()])],
                'user_id':          request.env.user.id,  # Add user_id like Cloud/Software
            }

            # Optional: set default stage
            draft_stage = request.env.ref('odoo_website_helpdesk.stage_draft', raise_if_not_found=False)
            if draft_stage:
                vals['stage_id'] = draft_stage.id
            
            # Set default quantity (required by parent model)
            vals['quantity'] = 1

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

            # Render Success Page
            return request.render("odoo_website_helpdesk.hardware_ticket_submitted", {
                'ticket': ticket,
            })

        except Exception as e:
            _logger.exception("Hardware ticket submission failed")
            return request.redirect('/helpdesk/hardware?error=server_error')