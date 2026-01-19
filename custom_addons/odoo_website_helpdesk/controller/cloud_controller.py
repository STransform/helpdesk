# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request
import base64

class CloudHelpdeskController(http.Controller):

    @http.route('/helpdesk/select_type', type='http', auth='user', website=True)
    def select_type(self, **kw):
        return request.render("odoo_website_helpdesk.support_type_selection", {})

    def _get_cloud_prefill(self):
        """Get prefill values from last cloud ticket"""
        prefill = {}
        partner = request.env.user.partner_id
        
        # Get last ticket from this user
        last_ticket = request.env['ticket.helpdesk.cloud'].sudo().search([
            ('customer_id', '=', partner.id)
        ], order='create_date desc', limit=1)
        
        if last_ticket:
            # Use ticket data as primary source
            prefill = {
                'project_name': last_ticket.project_name or '',
                'tenant_id': last_ticket.tenant_id or '',
            }
        else:
            # Fallback to partner data if no previous ticket
            prefill = {
                'project_name': partner.company_name or '',
                'tenant_id': getattr(partner, 'tenant_id', '') or '',
            }
        
        return prefill
    
    @http.route('/helpdesk/cloud', type='http', auth='user', website=True)
    def cloud_form(self, **kw):
        user = request.env.user
        partner = user.partner_id
        
        # Get prefill from last ticket
        prefill = self._get_cloud_prefill()

        values = {
            'user_id': user,
            'partner': partner,
            'customer_name': partner.name or '',
            'email': partner.email or '',
            'phone': partner.phone or '',
            'company_name': partner.company_name or '',
            # Use prefill values, fallback to partner, then empty string
            'project_name': prefill.get('project_name') or partner.company_name or '',
            'tenant_id': prefill.get('tenant_id') or getattr(partner, 'tenant_id', '') or '',
        }
        values.update(self._get_cloud_translations())
        return request.render("odoo_website_helpdesk.cloud_ticket_form", values)

    @http.route('/helpdesk/cloud_submit', type='http', auth='user', website=True, methods=['POST'], csrf=True)
    def cloud_submit(self, **post):
        form = request.httprequest.form
        files = request.httprequest.files
        issue_type = form.get('issue_type')

        vals = {
            'subject': form.get('subject'),
            'customer_name': form.get('customer_name'),
            'email': form.get('email'),
            'phone': form.get('phone'),
            'issue_type': issue_type,
            'severity': form.get('severity') or 'critical',
            'project_name': form.get('project_name'),
            'tenant_id': form.get('tenant_id'),
        }

        if issue_type == 'technical':
            vals['description'] = form.get('description')
        elif issue_type == 'financial':
            vals['description'] = form.get('billing_description') or "Financial issue submitted via website form."
            vals['billing_description'] = form.get('billing_description')
        elif issue_type == 'management':
            vals['description'] = form.get('management_reason') or "Management/escalation issue submitted via website form."
            vals['management_reason'] = form.get('management_reason')

        if issue_type == 'technical':
            vals.update({
                'affected_component': form.get('affected_component') or False,
                'instance_ids': form.get('instance_ids'),
                'error_logs': form.get('error_logs'),
                'issue_time': False,
            })
            issue_time_raw = form.get('issue_time')
            if issue_time_raw:
                try:
                    vals['issue_time'] = issue_time_raw.replace('T', ' ') + ':00'
                except Exception:
                    pass

        elif issue_type == 'financial':
            vals.update({
                'invoice_id': form.get('invoice_id'),
                'billing_period': form.get('billing_period'),
            })

        if request.env.user._is_public():
            partner = request.env['res.partner'].sudo().search([('email', '=', vals['email'])], limit=1)
            if not partner:
                partner = request.env['res.partner'].sudo().create({
                    'name': vals['customer_name'],
                    'email': vals['email'],
                    'phone': vals.get('phone'),
                    'is_company': False,
                })
            vals['customer_id'] = partner.id
        else:
            vals['customer_id'] = request.env.user.partner_id.id
            vals['user_id'] = request.env.user.id

        ticket = request.env['ticket.helpdesk.cloud'].sudo().create(vals)

        attachment_ids = []
        for file in files.getlist('ticket_attachment'):
            if file and file.filename:
                try:
                    attachment = request.env['ir.attachment'].sudo().create({
                        'name': file.filename,
                        'datas': base64.encodebytes(file.read()),
                        'mimetype': file.content_type or 'application/octet-stream',
                        'res_model': 'ticket.helpdesk.cloud',
                        'res_id': ticket.id,
                        'public': True,
                    })
                    attachment_ids.append(attachment.id)
                except Exception as e:
                    print(f"Failed to upload attachment {file.filename}: {e}")

        if attachment_ids:
            ticket.sudo().write({'attachment_ids': [(6, 0, attachment_ids)]})

        # Pass ui translations to success page
        translations = self._get_cloud_translations()
        return request.render("odoo_website_helpdesk.cloud_ticket_submitted", {
            'ticket': ticket,
            'ticket_id': ticket.name or ticket.id,
            'ui': translations['ui'],
        })

    def _get_cloud_translations(self):
        lang = request.env.context.get('lang', 'en_US')

        placeholders = {
            'am_ET': {
                'customer_name': 'ሙሉ ስምዎ',
                'email': 'ኢሜይልዎ',
                'phone': 'ስልክ ቁጥር',
                'project_name': 'የድርጅት / ፕሮጀክት ስም',
                'tenant_id': 'የፕሮጀክት መለያ / Tenant ID',
                'subject': 'አጭር ማጠቃለያ',
                'description': 'ችግርዎን በዝርዝር ይግለጹ...',
                'billing_description': 'የክፍያ ችግር ዝርዝር መግለጫ',
                'management_reason': 'ለማኔጅመንት ትኩረት ምክንያት',
                'issue_time': 'ችግር የተከሰተበት ጊዜ',
                'instance_ids': 'VM / Instance ID(ዎች)',
                'invoice_id': 'ደረሰኝ / ግብይት ID',
                'billing_period': 'የክፍያ ጊዜ',
            },
            'om_ET': {
                'customer_name': 'Maqaa guutuu',
                'email': 'Imeelii kee',
                'phone': 'Lakkoofsa bilbilaa',
                'project_name': 'Maqaa dhaabbataa / pirojektii',
                'tenant_id': 'ID pirojektii / Tenant ID',
                'subject': 'Mataduree gabaabaa',
                'description': 'Rakkina kee guutummaatti ibsi...',
                'billing_description': 'Ibsa rakkina kaffaltii',
                'management_reason': 'Sababa manaajumantitti',
                'issue_time': 'Yeroo rakkina uumame',
                'instance_ids': 'ID Instansii / VM',
                'invoice_id': 'ID Invooyisii / Galii',
                'billing_period': 'Yeroo kaffaltii',
            }
        }.get(lang, {
            'customer_name': 'Full Name',
            'email': 'Email',
            'phone': 'Phone Number',
            'project_name': 'Organization / Project Name',
            'tenant_id': 'Project ID / Tenant ID',
            'subject': 'Brief Summary',
            'description': 'Describe your issue in detail...',
            'billing_description': 'Billing Issue Description',
            'management_reason': 'Reason for Management Attention',
            'issue_time': 'Time of Issue Occurrence',
            'instance_ids': 'VM / Instance ID(s)',
            'invoice_id': 'Invoice / Transaction ID',
            'billing_period': 'Billing Period',
        })

        ui_translations = {
            'am_ET': {
                'header_cloud': 'የክላውድ ድጋፍ ቲኬት',
                'sub_cloud': 'የክላውድ አገልግሎት ችግርዎን ያስገቡ',
                'label_name': 'ሙሉ ስም',
                'label_email': 'ኢሜይል',
                'label_phone': 'ስልክ ቁጥር',
                'label_project_name': 'የድርጅት / ፕሮጀክት ስም',
                'label_tenant_id': 'የፕሮጀክት መለያ / Tenant ID',
                'label_issue_type': 'የችግር ዓይነት',
                'label_severity': 'የችግሩ ከባድነት',
                'label_attachments': 'አባሪዎች',
                'label_subject': 'ርዕስ',
                'label_description': 'መግለጫ',
                'label_billing_description': 'የክፍያ ችግር መግለጫ',
                'label_management_reason': 'ለማኔጅመንት ትኩረት ምክንያት',
                'label_issue_time': 'ችግር የተከሰበት ጊዜ',
                'btn_submit': 'ቲኬት ላክ',
                'btn_cancel': 'ሰርዝ',
            },
            'om_ET': {
                'header_cloud': 'Tikeetii Deggersa Kilaawudii',
                'sub_cloud': 'Rakkoo servisii kilaawudii kee galchi',
                'label_name': 'Maqaa Guutuu',
                'label_email': 'Imeelii',
                'label_phone': 'Lakkoofsa Bilbilaa',
                'label_project_name': 'Maqaa Dhaabbata / Pirojektii',
                'label_tenant_id': 'ID Pirojektii / Tenant ID',
                'label_issue_type': 'Gosa Rakkinaa',
                'label_severity': 'Hamma Rakkinaa',
                'label_attachments': 'Ataachimentii',
                'label_subject': 'Mataduree',
                'label_description': 'Ibsa',
                'label_billing_description': 'Ibsa Rakkina Kaffaltii',
                'label_management_reason': 'Sababa Manaajumantii',
                'label_issue_time': 'Yeroo Rakkina Uumame',
                'btn_submit': 'Tikeetii Ergi',
                'btn_cancel': 'Haqi',
            }
        }.get(lang, {
            'header_cloud': 'Cloud Support Ticket',
            'sub_cloud': 'Submit your cloud service issue for fast resolution',
            'label_name': 'Full Name',
            'label_email': 'Email',
            'label_phone': 'Phone',
            'label_project_name': 'Organization / Project Name',
            'label_tenant_id': 'Project ID / Tenant ID',
            'label_issue_type': 'Issue Type',
            'label_severity': 'Severity',
            'label_attachments': 'Attachments',
            'label_subject': 'Subject',
            'label_description': 'Description',
            'label_billing_description': 'Billing Issue Description',
            'label_management_reason': 'Reason for Management Attention',
            'label_issue_time': 'Time of Issue Occurrence',
            'btn_submit': 'Submit Ticket',
            'btn_cancel': 'Cancel',
        })

        # Success page translations
        success_ui = {
            'am_ET': {
                'success_header_cloud': 'የክላውድ ጥያቄ ተቀባብሏል',
                'success_thanks': 'ምስጋና!',
                'success_cloud_message': 'የክላውድ ድጋፍ ቲኬትዎ',
                'success_created': 'በተሳካ ሁኔታ ተፈጥሯል።',
                'success_cloud_response': 'የእኛ ክላውድ መሐንዲሶች ጥያቄዎን ይገመግማሉ እና በ',
                'success_urgent_cloud': 'ለከፍተኛ የሰርቨር ችግሮች፣ በቀጥታ በስልክ ያነጋግሩን።',
                'btn_my_tickets': 'የእኔ ቲኬቶች',
                'btn_return_home': 'ወደ መነሻ ተመለስ',
            },
            'om_ET': {
                'success_header_cloud': 'Gaaffiin Kilaawudii Fudhatame',
                'success_thanks': 'Galatoomi!',
                'success_cloud_message': 'Tikeetii deeggarsa kilaawudii kee',
                'success_created': 'Kan milkaa\'inaan uumame.',
                'success_cloud_response': 'Injineraan kilaawudii keenya gaaffii kee ilaaluun',
                'success_urgent_cloud': 'Rakkoo seerivera cimaa ta\'eef, bilbilaa guutuun nu qunnamaa.',
                'btn_my_tickets': 'Tikkeetoota Kiyya',
                'btn_return_home': 'Gara Manaatti Deebi\'i',
            }
        }.get(lang, {
            'success_header_cloud': 'Cloud Request Received',
            'success_thanks': 'Thank you!',
            'success_cloud_message': 'Your cloud support ticket',
            'success_created': 'has been successfully created.',
            'success_cloud_response': 'Our cloud engineers will review your request and respond within',
            'success_urgent_cloud': 'For critical server outages, please contact us directly via phone.',
            'btn_my_tickets': 'My Tickets',
            'btn_return_home': 'Return Home',
        })

        ui_translations.update(success_ui)

        trans = {
            'am_ET': {
                'phone_digits': 'ስልክ ቁጥር በትክክል 10 አሃዝ መሆን አለበት።',
                'phone_start': 'ስልክ ቁጥር በ 0 መጀመር አለበት።',
                'future_time': 'የችግር መከሰት ጊዜ ወደፊት ሊሆን አይችልም።',
                'invalid_time': 'ልክ ያልሆነ የጊዜ ቅርጸት።',
            },
            'om_ET': {
                'phone_digits': 'Lakkoofsi bilbilaa dijiitii 10 qabaachuu qaba.',
                'phone_start': 'Lakkoofsi bilbilaa 0n eegaluu qaba.',
                'future_time': 'Yeroo uumamu rakkinaa kan fuuldura hin taane.',
                'invalid_time': 'Bifa yeroo sirrii hin taane.',
            }
        }.get(lang, {
            'phone_digits': 'Phone Number must be exactly 10 digits.',
            'phone_start': 'Phone Number must start with 0.',
            'future_time': 'The time of issue occurrence cannot be set in the future.',
            'invalid_time': 'Please enter a valid date and time.',
        })

        return {
            'ph': placeholders,
            'ui': ui_translations,
            'trans': trans,
        }


