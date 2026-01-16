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
        
        values = {
            'partner': partner,
            'customers': customers,
        }
        values.update(self._get_hardware_translations())
        return request.render("odoo_website_helpdesk.hardware_support_ticket_form", values)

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
                    'serial': '',  # ← to add real serial logic 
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

            # Render Success Page with translations
            translations = self._get_hardware_translations()
            return request.render("odoo_website_helpdesk.hardware_ticket_submitted", {
                'ticket': ticket,
                'ui': translations['ui'],
            })

        except Exception as e:
            _logger.exception("Hardware ticket submission failed")
            return request.redirect('/helpdesk/hardware?error=server_error')

    def _get_hardware_translations(self):
        lang = request.env.context.get('lang', 'en_US')

        placeholders = {
            'am_ET': {
                'customer_name': 'ሙሉ ስምዎ',
                'email': 'ኢሜይልዎ',
                'phone': 'ስልክ ቁጥር',
                'select_customer': '-- ደንበኛ ይምረጡ --',
                'select_issue_type': '-- የችግር ዓይነት ይምረጡ --',
                'subject': 'የሃርድዌር ችግር አጭር ማጠቃለያ',
                'description': 'ችግሩን በዝርዝር ይግለጹ',
            },
            'om_ET': {
                'customer_name': 'Maqaa guutuu',
                'email': 'Imeelii kee',
                'phone': 'Lakkoofsa bilbilaa',
                'select_customer': '-- Maamilaa filadhu --',
                'select_issue_type': '-- Gosa rakkinaa filadhu --',
                'subject': 'Mataduree gabaabaa rakkoo haardweerii',
                'description': 'Rakkina kee guutummaatti ibsi',
            }
        }.get(lang, {
            'customer_name': 'Full Name',
            'email': 'Email',
            'phone': 'Phone Number',
            'select_customer': '-- Select Customer --',
            'select_issue_type': '-- Select Issue Type --',
            'subject': 'Brief summary of the hardware problem',
            'description': 'Please describe the issue in detail',
        })

        ui_translations = {
            'am_ET': {
                'header_hardware': 'የሃርድዌር ድጋፍ ቲኬት',
                'sub_hardware': 'የሃርድዌር ችግርዎን በዝርዝር ይግለጹ',
                'label_customer': 'ደንበኛ / ድርጅት',
                'label_name': 'ስምዎ',
                'label_email': 'ኢሜይል',
                'label_phone': 'ስልክ',
                'label_issue_type': 'የችግር ዓይነት',
                'label_attachments': 'አባሪዎች',
                'label_products': 'የተገዙ ምርቶች',
                'label_total_price': 'ጠቅላላ ዋጋ:',
                'label_subject': 'ርዕስ',
                'label_description': 'መግለጫ',
                'btn_submit': 'አስገባ',
                'btn_cancel': 'ሰርዝ',
                'option_technical': 'ቴክኒካል',
                'option_financial': 'ፋይናንስ',
                'option_management': 'ማኔጅመንት',
            },
            'om_ET': {
                'header_hardware': 'Tikeetii Deggersa Haardweerii',
                'sub_hardware': 'Rakkoo haardweerii kee guutummaatti ibsi',
                'label_customer': 'Maamila / Dhaabbata',
                'label_name': 'Maqaa Kee',
                'label_email': 'Imeelii',
                'label_phone': 'Bilbila',
                'label_issue_type': 'Gosa Rakkinaa',
                'label_attachments': 'Attaachimentii',
                'label_products': 'Oomishaalee Bitaman',
                'label_total_price': 'Gatii Waliigalaa:',
                'label_subject': 'Mataduree',
                'label_description': 'Ibsa',
                'btn_submit': 'Galchi',
                'btn_cancel': 'Haqi',
                'option_technical': 'Teeknikaala',
                'option_financial': 'Faayinaansii',
                'option_management': 'Manaajimantii',
            }
        }.get(lang, {
            'header_hardware': 'Hardware Support Ticket',
            'sub_hardware': 'Describe your hardware issue in detail',
            'label_customer': 'Customer / Company',
            'label_name': 'Your Name',
            'label_email': 'Email',
            'label_phone': 'Phone',
            'label_issue_type': 'Issue Type',
            'label_attachments': 'Attachments',
            'label_products': 'Purchased Products',
            'label_total_price': 'TOTAL PRICE:',
            'label_subject': 'Subject',
            'label_description': 'Description',
            'btn_submit': 'Submit',
            'btn_cancel': 'Cancel',
            'option_technical': 'Technical',
            'option_financial': 'Financial',
            'option_management': 'Management',
        })

        # Success page translations
        success_ui = {
            'am_ET': {
                'success_header_hardware': 'የሃርድዌር ጥያቄ ተቀብሏል',
                'success_thanks': 'ምስጋና!',
                'success_hardware_message': 'የሃርድዌር ድጋፍ ቲኬትዎ',
                'success_created': 'በተሳካ ሁኔታ ተፈጥሯል።',
                'success_hardware_response': 'የእኛ ቴክኒሻኖች ጥያቄዎን ይገመግማሉ እና በቅርቡ ያነጋግሩዎታል።',
                'btn_my_tickets': 'የእኔ ቲኬቶች',
                'btn_return_home': 'ወደ መነሻ ተመለስ',
            },
            'om_ET': {
                'success_header_hardware': 'Gaaffiin Haardweerii Fudhatame',
                'success_thanks': 'Galatoomaa!',
                'success_hardware_message': 'Tikeetii deeggarsa haardweerii kee',
                'success_created': 'milkaa\'inaan uumame.',
                'success_hardware_response': 'Teekniishaanoonni keenya gaaffii kee ilaaluun yeroo gabaabaa keessatti si quunnamu.',
                'btn_my_tickets': 'Tikkeetoota Kiyya',
                'btn_return_home': 'Gara fuula jalqabaatti deebi\'i',
            }
        }.get(lang, {
            'success_header_hardware': 'Hardware Request Received',
            'success_thanks': 'Thank you!',
            'success_hardware_message': 'Your hardware support ticket',
            'success_created': 'has been successfully created.',
            'success_hardware_response': 'Our technicians will review your request and contact you shortly.',
            'btn_my_tickets': 'My Tickets',
            'btn_return_home': 'Return Home',
        })

        ui_translations.update(success_ui)

        trans = {
            'am_ET': {
                'phone_digits': 'ስልክ ቁጥር በትክክል 10 አሃዝ መሆን አለበት።',
                'phone_start': 'ስልክ ቁጥር በ 0 መጀመር አለበት።',
                'error_missing_fields': 'እባክዎ ሁሉንም አስፈላጊ መስኮች ይሙሉ',
                'error_general': 'ስህተት ተከስቷል። እባክዎ እንደገና ይሞክሩ።',
            },
            'om_ET': {
                'phone_digits': 'Lakkoofsi bilbilaa dijiitii 10 qabaachuu qaba.',
                'phone_start': 'Lakkoofsi bilbilaa 0n eegaluu qaba.',
                'error_missing_fields': 'Mee dirreewwan barbaachisoo hunda guuti',
                'error_general': 'Dogongora uumame. Mee irra deebi\'ii yaali.',
            }
        }.get(lang, {
            'phone_digits': 'Phone Number must be exactly 10 digits.',
            'phone_start': 'Phone Number must start with 0.',
            'error_missing_fields': 'Please fill all required fields',
            'error_general': 'An error occurred. Please try again.',
        })

        return {
            'ph': placeholders,
            'ui': ui_translations,
            'trans': trans,
        }
