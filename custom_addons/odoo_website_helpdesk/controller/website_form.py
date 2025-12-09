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
                      'location_id', 'customer_name', 'email_from',
                      'quantity', 'logistic_phone'):
            val = request.httprequest.args.get(field)
            if val:
                prefill[field] = val

        ticket_id = request.session.get('last_ticket_id')
        if not ticket_id:
            # Fallback to cookie (24h persistence)
            ticket_id = request.httprequest.cookies.get('helpdesk_last_ticket_id')
            if ticket_id and ticket_id.isdigit():
                ticket_id = int(ticket_id)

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
                    'quantity'        : ticket.quantity or '',
                    'officer_name'    : ticket.officer_name or '',
                    'device_name'     : ticket.device_name or '',
                    'logistic_phone'  : ticket.logistic_phone or '',
                    'logistics_category' : ticket.logistics_category or '',
                    'consent_form_type_id' : ticket.consent_form_type_id.ids if ticket.consent_form_type_id else [],
                    'bank_account'    : ticket.bank_account or '',
                    'registration_number' : ticket.registration_number or '',
                    'username' : ticket.username or '',
                })
        session_prefill = request.session.get('helpdesk_prefill', {})
        prefill.update(session_prefill)
        return prefill

    @http.route('/helpdesk_ticket', type='http', auth='public', website=True, sitemap=True)
    def helpdesk_ticket_page(self, **kw):
        prefill = self._get_prefill_values()  # Call once
        
        # 1. Get current language from request context
        lang = request.env.context.get('lang', 'en_US')
        
        # Direct translation mapping - bypasses function
        translations = {
            'am_ET': {  # Amharic
                'phone_digits': 'ስልክ ቁጥር በትክክል 10 አሃዝ መሆን አለበት።',
                'phone_start': 'ስልክ ቁጥር በ 0 መጀመር አለበት።',
                'bank_digits': 'የባንክ ሂሳብ ቁጥር በትክክል 13 አሃዝ መሆን አለበት።',
                'reg_digits': 'የምዝገባ ቁጥር በትክክል 29 አሃዝ መሆን አለበት።',
                'date_past': 'ቀን ያለፈ ሊሆን አይችልም።',
                'date_format': 'ልክ ያልሆነ የቀን ቅርጸት።',
                'quantity_positive': 'ብዛት ከዜሮ የሚበልጥ ኢንቲጀር መሆን አለበት።',
            },
            'om_ET': {  # Afaan Oromoo
                'phone_digits': 'Lakkoofsi bilbilaa dijiitii 10 qabaachuu qaba.',
                'phone_start': 'Lakkoofsi bilbilaa 0n eegaluu qaba.',
                'bank_digits': 'Lakkoofsi herrega baankii dijiitii 13 qabaachuu qaba.',
                'reg_digits': 'Lakkoofsi galmee dijiitii 29 qabaachuu qaba.',
                'date_past': 'Guyyaan geejjibaa guyyaa darbe keessa ta\'uu hin danda\'u.',
                'date_format': 'Bifa guyyaa sirrii hin taane.',
                'quantity_positive': 'Baay\'inni lakkoofsa zeeroo olii ta\'uu qaba.',
            }
        }
        
        # Get translations for current language, fallback to English
        current_trans = translations.get(lang, {
            'phone_digits': 'Phone Number must be exactly 10 digits.',
            'phone_start': 'Phone Number must start with 0.',
            'bank_digits': 'Bank Account must be exactly 13 digits.',
            'reg_digits': 'Registration Number must be exactly 29 digits.',
            'date_past': 'Transportation Date cannot be in the past.',
            'date_format': 'Invalid date format.',
            'quantity_positive': 'Quantity must be a positive integer greater than zero.',
        })
        placeholders = {
        'am_ET': {
            'customer_name': 'ሙሉ ስምዎ',
            'email': 'ኢሜይልዎ',
            'phone': 'ስልክ ቁጥር',
            'location': '-- ቦታ ይምረጡ --',
            'problem_type': '-- የችግር ዓይነት ይምረጡ --',
            'category': '-- ምድብ ይምረጡ --',
            'anydesk': '123 456 789',
            'kit_number': 'የኪት ቁጥር',
            'kit_type': '-- የኪት ዓይነት ይምረጡ --',
            'subject': 'አጭር ማጠቃለያ',
            'description': 'ችግርዎን በዝርዝር ይግለጹ...',
            'quantity': 'ብዛት (ጥቅል)',
            'logistic_phone': 'ስልክ ቁጥር',
            'device_name': 'የመሣሪያ ስም',
            'officer_name': 'የኦፊሰር ስም',
            'transportation_date': 'የትራንስፖርት ቀን',
            'username': 'የተጠቃሚ ስም',
            'bank_account': 'የባንክ ሂሳብ ቁጥር',
            'registration_number': 'የምዝገባ ቁጥር',
        },
        'om_ET': {
            'customer_name': 'Maqaa guutuu',
            'email': 'Imeelii kee',
            'phone': 'Lakkoofsa bilbilaa',
            'location': '-- Bakka filadhu --',
            'problem_type': 'Gosa rakkinakeetii filadhu, oduu dhiisiitii!',
            'category': 'Ramaddii filadhu ',
            'anydesk': '123 456 789',
            'kit_number': 'Lakkoofsa kitii',
            'kit_type': 'Gosa kitii',
            'subject': 'Mataduree',
            'description': 'Rakkina kee guutummaatti ibsi...',
            'quantity': "Baay'inna (paakeejii)",
            'logistic_phone': 'Lakkoofsa bilbilaa',
            'device_name': 'Maqaa meeshaa',
            'officer_name': 'Maqaa ogeessa',
            'transportation_date': 'Guyyaa geejjiba',
            'username': 'Maqaa fayyadamaa',
            'bank_account': 'Lakkoofsa akkaauntii baankii',
            'registration_number': 'Lakkoofsa galmee',
        }
    }.get(lang, {  # fallback to English keys
        'customer_name': 'Your name',
        'email': 'you@example.com',
        'phone': 'Phone number',
        'location': '-- Select Location --',
        'problem_type': '-- Select Problem Type --',
        'anydesk': '123 456 789',
        'kit_number': 'Kit Number',
        'kit_type': '-- Select Kit Type --',
        'subject': 'Brief summary',
        'description': 'Describe your issue in detail...',
        'quantity': 'Quantity',
        'logistic_phone': 'Phone Number',
        'device_name': 'Device Name',
        'officer_name': 'Officer Name',
        'transportation_date': 'Transportation Date',
        'username': 'Username',
        'registration_number': 'Registration Number',
    })
        # This used to create a plain Python dict with translations based on current language
        # Passes it directly into the template via values
        # second step is in the website_form.xml qweb templates 
        values = {
        'prefill': prefill,
        'locations': request.env['ticket.location'].sudo().search([]),
        'types': request.env['helpdesk.type'].sudo().search([]),
        'kit_types': request.env['ticket.kit.type'].sudo().search([]),
        'categories': request.env['helpdesk.category'].sudo().search([('website_published', '=', True)]),
        'trans': current_trans,
        'ph': placeholders,
    }

        # Check if user is a Supervisor
        is_supervisor = request.env.user.has_group('odoo_website_helpdesk.helpdesk_user')

        if is_supervisor:
            return request.render('odoo_website_helpdesk.supervisor_ticket_form', values)

        return request.render('odoo_website_helpdesk.ticket_form', values)


class WebsiteFormInherit(WebsiteForm):
    def _handle_website_form(self, model_name, **kwargs):
        if model_name == 'ticket.helpdesk':
            lowest_stage = request.env['ticket.stage'].sudo().search([], order='sequence asc', limit=1)
            if not lowest_stage:
                return json.dumps({'error': "No stage found."})

            # === Partner Handling (same as before) ===
            if request.env.user.id != request.env.ref('base.public_user').id:
                partner = request.env.user.partner_id
            else:
                email = kwargs.get('email_from') or kwargs.get('email')
                partner = request.env['res.partner'].sudo().search([('email', '=', email)], limit=1)
                if not partner:
                    partner = request.env['res.partner'].sudo().create({
                        'name': kwargs.get('customer_name') or email or "Website User",
                        'email': email,
                        'phone': kwargs.get('phone'),
                    })

            # === Build Values – NOW INCLUDING ALL LOGISTIC FIELDS ===
            rec_val = {
                'customer_id': partner.id,
                'customer_name': kwargs.get('customer_name'),
                'subject': kwargs.get('subject'),
                'description': kwargs.get('description'),
                'email': kwargs.get('email_from') or kwargs.get('email'),
                'phone': kwargs.get('phone'),
                'location_id': kwargs.get('location_id'),
                'ticket_type_id': kwargs.get('ticket_type_id'),
                'category_id': kwargs.get('category_id'),
                'kit_type_id': kwargs.get('kit_type_id'),
                'any_desk_address': kwargs.get('any_desk_address'),
                'kit_number': kwargs.get('kit_number'),
                'severity': kwargs.get('severity', 'medium'),
                'stage_id': lowest_stage.id,

                # === LOGISTIC SUPPORT FIELDS  ===
                'quantity': kwargs.get('quantity'),
                'logistic_phone': kwargs.get('logistic_phone'),
                'logistics_category': kwargs.get('logistics_category'),
                'consent_form_type_id': [(6, 0, [int(y) for x in request.httprequest.form.getlist('consent_form_type_id') for y in x.split(',') if y.strip()])] if request.httprequest.form.getlist('consent_form_type_id') else False,
                'device_name': kwargs.get('device_name'),
                'officer_name': kwargs.get('officer_name'),
                'location_to': kwargs.get('location_to'),
                'bank_account': kwargs.get('bank_account'),
                'registration_number': kwargs.get('registration_number'),
                'username': kwargs.get('username'),
                'transportation_date': kwargs.get('transportation_date'),
            }

            # Convert empty strings to False (clean data)
            rec_val = {k: v or False for k, v in rec_val.items() if v != ''}

            # === Supervisor Auto-Assign Logic ===
            if request.env.user.has_group('odoo_website_helpdesk.helpdesk_user'):
                logistics_group = request.env.ref('odoo_website_helpdesk.helpdesk_logistics_personnel', raise_if_not_found=False)
                if logistics_group and logistics_group.sudo().users:
                    rec_val['assigned_user_id'] = logistics_group.sudo().users[0].id

                # Use supervisor's contact info if not provided
                if not rec_val.get('email'):
                    rec_val['email'] = request.env.user.email
                if not rec_val.get('phone') and not rec_val.get('logistic_phone'):
                    rec_val['logistic_phone'] = request.env.user.phone

            # === Auto-Assign Logic for TECH, ADMIN, and FINANCE Categories ===
            if kwargs.get('category_id'):
                category = request.env['helpdesk.category'].sudo().browse(int(kwargs.get('category_id')))
                if category.exists() and category.code in ('TECH', 'ADMIN', 'FINANCE'):
                     if request.env.user.id != request.env.ref('base.public_user').id:
                        rec_val['assigned_user_id'] = request.env.user.id

            # === Create Ticket ===
            ticket = request.env['ticket.helpdesk'].sudo().create(rec_val)

            # === Save Session for Thank You Page ===
            request.session['last_ticket_id'] = ticket.id
            request.session['ticket_id'] = ticket.id
            request.session['ticket_number'] = ticket.name

            # === Save Cookie for 24h Persistence ===
            if hasattr(request, 'future_response'):
                request.future_response.set_cookie('helpdesk_last_ticket_id', str(ticket.id), max_age=86400)


            # === Handle File Attachments ===
            attachments = []
            for file_field in request.httprequest.files.getlist('ticket_attachment'):
                if file_field and file_field.filename:
                    attachment = request.env['ir.attachment'].sudo().create({
                        'name': file_field.filename,
                        'datas': base64.encodebytes(file_field.read()),
                        'res_model': 'ticket.helpdesk',
                        'res_id': ticket.id,
                        'public': True,
                        'type': 'binary',
                    })
                    attachments.append(attachment.id)

            if attachments:
                ticket.sudo().write({'attachment_ids': [(6, 0, attachments)]})

            return json.dumps({'id': ticket.id})

        return super()._handle_website_form(model_name, **kwargs)