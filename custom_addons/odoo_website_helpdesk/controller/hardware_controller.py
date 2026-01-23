# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
import base64
import logging
import xmlrpc.client
from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

class HardwareSupportController(http.Controller):

    def _get_external_connection(self):
        """Helper to return models, db, uid, password for external connection"""
        ICP = request.env['ir.config_parameter'].sudo()
        url = ICP.get_param('odoo_website_helpdesk.external_project_url')
        db = ICP.get_param('odoo_website_helpdesk.external_project_db')
        username = ICP.get_param('odoo_website_helpdesk.external_project_user')
        password = ICP.get_param('odoo_website_helpdesk.external_project_password')

        if not all([url, db, username, password]):
            return None, None, None, None

        try:
            common = xmlrpc.client.ServerProxy('{}/xmlrpc/2/common'.format(url))
            uid = common.authenticate(db, username, password, {})
            if not uid:
                return None, None, None, None
            models = xmlrpc.client.ServerProxy('{}/xmlrpc/2/object'.format(url))
            return models, db, uid, password
        except Exception as e:
            _logger.error("External Connection Failed: %s", str(e))
            return None, None, None, None

    @http.route('/helpdesk/hardware', type='http', auth="user", website=True, methods=['GET'])
    def hardware_form(self, **kw):
        # Optional: prefill logged-in user's partner
        partner = request.env.user.partner_id
        
        # Prepare customers list (External First, then Local Fallback/Merge)
        customers = request.env['res.partner']
        
        models, db, uid, password = self._get_external_connection()
        if models:
            try:
                # 1. Externally Search for Confirmed Sales Orders
                ext_so_ids = models.execute_kw(db, uid, password, 'sale.order', 'search', [
                    [['state', 'in', ['sale', 'done']]]
                ])
                if ext_so_ids:
                    # 2. Get their Partner IDs
                    ext_sos = models.execute_kw(db, uid, password, 'sale.order', 'read', [ext_so_ids], {'fields': ['partner_id']})
                    
                    # unique external partner ids (tuples: [id, name])
                    ext_partner_tuples = {} 
                    for so in ext_sos:
                        if so.get('partner_id'):
                            # partner_id is [id, name]
                            pid = so['partner_id'][0]
                            pname = so['partner_id'][1]
                            ext_partner_tuples[pid] = pname
                    # email/phone to match effectively.
                    if ext_partner_tuples:
                        ext_pids = list(ext_partner_tuples.keys())
                        ext_partners_data = models.execute_kw(db, uid, password, 'res.partner', 'read', [ext_pids], {'fields': ['name', 'email', 'phone']})
                        
                        # 4. Sync to Local odoo_website_helpdesk
                        synced_ids = []
                        for ext_p in ext_partners_data:
                            # Match by email (precision) or name (fuzzy)
                            domain = []
                            if ext_p.get('email'):
                                domain = [('email', '=', ext_p['email'])]
                            elif ext_p.get('name'):
                                domain = [('name', '=', ext_p['name'])]
                            
                            local_p = request.env['res.partner'].sudo().search(domain, limit=1)
                            if local_p:
                                synced_ids.append(local_p.id)
                            else:
                                # Create
                                new_p = request.env['res.partner'].sudo().create({
                                    'name': ext_p.get('name'),
                                    'email': ext_p.get('email'),
                                    'phone': ext_p.get('phone'),
                                    # store external id reference if we had a field, but for now just sync is enough
                                })
                                synced_ids.append(new_p.id)
                        
                        if synced_ids:
                            customers = request.env['res.partner'].sudo().browse(synced_ids)
            except Exception as e:
                _logger.error("Error fetching external customers: %s", e)
        
        # If external failed or returned nothing, fall back to local confirmed SOs (legacy behavior)
        if not customers:
             sale_orders = request.env['sale.order'].sudo().search([
                ('state', 'in', ['sale', 'done'])
            ])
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

        # 1. Identify Local Customer
        local_customer = request.env['res.partner'].sudo().browse(customer_id)
        if not local_customer.exists():
            return []

        models, db, uid, password = self._get_external_connection()
        product_map = {}

        if models:
            try:
                # 2. Find External Partner
                ext_partner_id = False
                if local_customer.email:
                    res = models.execute_kw(db, uid, password, 'res.partner', 'search', [[['email', '=', local_customer.email]]])
                    if res: ext_partner_id = res[0]
                
                if not ext_partner_id:
                     res = models.execute_kw(db, uid, password, 'res.partner', 'search', [[['name', '=', local_customer.name]]])
                     if res: ext_partner_id = res[0]
                
                if ext_partner_id:
                     # 3. Fetch External Sale Lines for this partner
                     # Optimisation: Search sale.order first to limit lines? Or directly lines.
                     # Searching lines directly is easier.
                     line_ids = models.execute_kw(db, uid, password, 'sale.order.line', 'search', [
                         [['order_id.partner_id', '=', ext_partner_id], ['order_id.state', 'in', ['sale', 'done']]]
                     ])
                     
                     if line_ids:
                         lines_data = models.execute_kw(db, uid, password, 'sale.order.line', 'read', [line_ids], {'fields': ['product_id', 'price_unit', 'name']})
                         
                         # 4. Sync Products
                         for line in lines_data:
                             # product_id is [id, name]
                             if not line.get('product_id'): continue
                             
                             ext_p_name = line['product_id'][1]
                             price = line.get('price_unit', 0.0)
                             
                             # Check local existence
                             local_product = request.env['product.product'].sudo().search([('name', '=', ext_p_name)], limit=1)
                             if not local_product:
                                 # Create minimal product
                                 local_product = request.env['product.product'].sudo().create({
                                     'name': ext_p_name,
                                     'type': 'consu', # Default
                                     'lst_price': price,
                                 })
                             
                             if local_product.id not in product_map:
                                 product_map[local_product.id] = {
                                     'id': local_product.id,
                                     'name': local_product.display_name,
                                     'price': price, # Use price from SO line? or product price? Using SO line price approx
                                     'serial': '',
                                 }
            except Exception as e:
                _logger.error("External Product Sync Failed: %s", e)
        
        lines = request.env['sale.order.line'].sudo().search([
            ('order_id.partner_id', '=', customer_id),
            ('order_id.state', 'in', ['sale', 'done']),
            ('product_id.type', 'in', ['product', 'consu']),
        ])
        
        for line in lines.sorted('create_date', reverse=True):
             pid = line.product_id.id
             if pid not in product_map:
                 product_map[pid] = {
                     'id': pid,
                     'name': line.product_id.display_name,
                     'price': line.price_unit,
                     'serial': '',
                 }

        result = list(product_map.values())
        _logger.info("Returning %d unique products for customer %s", len(result), customer_id)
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

            # set default stage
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
