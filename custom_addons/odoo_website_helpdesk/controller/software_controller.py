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
        # To add translation route to software ticket form
        values.update(self._get_software_translations())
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
    def _get_software_translations(self):
        lang = request.env.context.get('lang', 'en_US')

        # Placeholders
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

        # UI Labels & Headers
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
                'header_software': 'Tikeetii Deggersa moosaajii',
                'sub_software': 'Rakkoo kee sirriitti ibsi',
                'label_name': 'Maqaa Guutuu',
                'label_email': 'Imeelii',
                'label_phone': 'Lakkoofsa Bilbilaa',
                'label_company': 'Maqaa Dhaabbataa',
                'label_developer': 'Garee Qopheessituu',
                'label_modules': 'Moojulaa',
                'label_severity': 'Hamma Rakkinaa',
                'label_attachments': 'Attaachimentii',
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

        # Validation messages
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