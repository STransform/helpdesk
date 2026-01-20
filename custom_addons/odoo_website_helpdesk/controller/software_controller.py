# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
import base64

class SoftwareHelpdeskController(http.Controller):

    def _get_software_prefill(self):
        """Get prefill values from last software ticket"""
        prefill = {}
        partner = request.env.user.partner_id
        
        # Get last ticket from this user
        last_ticket = request.env['ticket.helpdesk.software'].sudo().search([
            ('customer_id', '=', partner.id)
        ], order='create_date desc', limit=1)
        
        if last_ticket:
            prefill = {
                'company_name': last_ticket.company_name or partner.company_name or '',
                'project_type': last_ticket.project_type or partner.project_type or '',
                'project_module_names': last_ticket.project_module_names or partner.project_module_names or '',
            }
        
        return prefill
    
    @http.route('/helpdesk/software', type='http', auth='user', website=True)
    def software_form(self, **kw):
        user = request.env.user
        partner = user.partner_id
        
        # Get prefill from last ticket
        prefill = self._get_software_prefill()
        
        values = {
            'user_id': user,
            'partner': partner,
            'company_name': prefill.get('company_name', partner.company_name or ''),
            'project_type': prefill.get('project_type', partner.project_type or ''),
            'project_module_names': prefill.get('project_module_names', partner.project_module_names or ''),
        }
        values.update(self._get_software_translations())
        return request.render("odoo_website_helpdesk.software_ticket_form", values)

    @http.route('/helpdesk/software_submit', type='http', auth='user', website=True, methods=['POST'], csrf=True)
    def software_submit(self, **post):
        form = request.httprequest.form
        files = request.httprequest.files
        user = request.env.user
        partner = user.partner_id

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

        ticket = request.env['ticket.helpdesk.software'].sudo().create(vals)

        attachment_ids = []
        for file in files.getlist('ticket_attachment'):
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

        # Pass ui translations to success page
        translations = self._get_software_translations()
        return request.render("odoo_website_helpdesk.software_ticket_submitted", {
            'ticket': ticket,
            'ticket_id': ticket.name,
            'ui': translations['ui'],
        })

    def _get_software_translations(self):
        lang = request.env.context.get('lang', 'en_US')

        placeholders = {
            'am_ET': {
                'customer_name': 'ሙሉ ስምዎ',
                'email': 'ኢሜይልዎ',
                'phone': 'ስልክ ቁጥር',
                'company_name': 'የድርጅትዎ ስም',
                'project_type': 'የፕሮጀክት ዓይነት',
                'project_module_names': 'ሞጁሎች (ለምሳሌ፡ Sales, Inventory)',
                'subject': 'አጭር ማጠቃለያ',
                'description': 'ችግርዎን በዝርዝር ይግለጹ...',
            },
            'om_ET': {
                'customer_name': 'Maqaa guutuu',
                'email': 'Imeelii kee',
                'phone': 'Lakkoofsa bilbilaa',
                'company_name': 'Maqaa dhaabbata kee',
                'project_type': 'Gosa pirojektii',
                'project_module_names': 'Moojulaalee (fkn: Sales, Inventory)',
                'subject': 'Mataduree gabaabaa',
                'description': 'Rakkina kee guutummaatti ibsi...',
            }
        }.get(lang, {
            'customer_name': 'Full Name',
            'email': 'Email',
            'phone': 'Phone Number',
            'company_name': 'Your Company',
            'project_type': 'Developer',
            'project_module_names': 'Modules (e.g. Sales, Inventory)',
            'subject': 'Brief Summary',
            'description': 'Detailed explanation...',
        })

        ui_translations = {
            'am_ET': {
                'header_software': 'የሶፍትዌር ድጋፍ ቲኬት',
                'sub_software': 'ችግርዎን በትክክል ይግለጹ',
                'label_name': 'ሙሉ ስም',
                'label_email': 'ኢሜይል',
                'label_phone': 'ስልክ ቁጥር',
                'label_company': 'የድርጅትዎ ስም',
                'label_developer': 'የፕሮጀክት ገንቢ',
                'label_modules': 'ሞጁሎች',
                'label_severity': 'የችግሩ ከባድነት',
                'label_attachments': 'አባሪዎች',
                'label_subject': 'ርዕስ',
                'label_description': 'መግለጫ',
                'btn_submit': 'ቲኬት ላክ',
                'btn_cancel': 'ሰርዝ',
            },
            'om_ET': {
                'header_software': 'Tikeetii Deggersa Mosaajii',
                'sub_software': 'Rakkoo kee sirriitti ibsi',
                'label_name': 'Maqaa Guutuu',
                'label_email': 'Imeelii',
                'label_phone': 'Lakkoofsa Bilbilaa',
                'label_company': 'Maqaa Dhaabbataa',
                'label_developer': 'Garee Qopheessituu',
                'label_modules': 'Moojulaalee',
                'label_severity': 'Hamma Rakkinaa',
                'label_attachments': 'Ataachimentii',
                'label_subject': 'Mataduree',
                'label_description': 'Ibsa',
                'btn_submit': 'Tikeetii Ergi',
                'btn_cancel': 'Haqi',
            }
        }.get(lang, {
            'header_software': 'Software Support Ticket',
            'sub_software': 'Please provide accurate details for faster resolution',
            'label_name': 'Full Name',
            'label_email': 'Email',
            'label_phone': 'Phone',
            'label_company': 'Your Company',
            'label_developer': 'Developer',
            'label_modules': 'Modules',
            'label_severity': 'Severity',
            'label_attachments': 'Attachments',
            'label_subject': 'Subject',
            'label_description': 'Description',
            'btn_submit': 'Submit Ticket',
            'btn_cancel': 'Cancel',
        })

        # Success page translations
        success_ui = {
            'am_ET': {
                'success_header_software': 'የድጋፍ ቲኬት ተቀባብሏል',
                'success_thanks': 'ምስጋና!',
                'success_software_message': 'የሶፍትዌር ድጋፍ ቲኬትዎ',
                'success_created': 'በተሳካ ሁኔታ ተፈጥሯል።',
                'success_software_response': 'የእኛ ሶፍትዌር መሐንዲሶች ሪፖርትዎን ይተነትናሉ እና በ',
                'success_urgent_software': 'ለከፍተኛ የምርት መቆራረጥ ችግሮች፣ በቀጥታ በስልክ ያነጋግሩን።',
                'btn_my_tickets': 'የእኔ ቲኬቶች',
                'btn_return_home': 'ወደ መነሻ ተመለስ',
            },
            'om_ET': {
                'success_header_software': 'Tikeetii Deggersa Mosaajii Fudhatame',
                'success_thanks': 'Galatoomi!',
                'success_software_message': 'Tikeetii deeggarsa Mosaajii kee',
                'success_created': 'Kan milkaa\'inaan uumame.',
                'success_software_response': 'Injineraan Mosaajii keenya raphoortii kee ilaaluun',
                'success_urgent_software': 'Rakkoo sooftiweer cimaa ta\'eef, bilbilaa guutuun nu qunnamaa.',
                'btn_my_tickets': 'Tikkeetoota Kiyya',
                'btn_return_home': 'Gara Manaatti Deebi\'i',
            }
        }.get(lang, {
            'success_header_software': 'Support Ticket Received',
            'success_thanks': 'Thank you!',
            'success_software_message': 'Your software support ticket',
            'success_created': 'has been successfully created.',
            'success_software_response': 'Our software engineers will analyze your report and respond within',
            'success_urgent_software': 'For urgent production-blocking issues, please contact us directly via phone.',
            'btn_my_tickets': 'My Tickets',
            'btn_return_home': 'Return Home',
        })

        ui_translations.update(success_ui)

        trans = {
            'am_ET': {
                'phone_digits': 'ስልክ ቁጥር በትክክል 10 አሃዝ መሆን አለበት።',
                'phone_start': 'ስልክ ቁጥር በ 0 መጀመር አለበት።',
            },
            'om_ET': {
                'phone_digits': 'Lakkoofsi bilbilaa dijiitii 10 qabaachuu qaba.',
                'phone_start': 'Lakkoofsi bilbilaa 0n eegaluu qaba.',
            }
        }.get(lang, {
            'phone_digits': 'Phone Number must be exactly 10 digits.',
            'phone_start': 'Phone Number must start with 0.',
        })

        return {
            'ph': placeholders,
            'ui': ui_translations,
            'trans': trans,
        }