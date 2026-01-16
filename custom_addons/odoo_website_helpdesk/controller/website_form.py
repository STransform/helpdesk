# -*- coding: utf-8 -*-
import json
import base64
from odoo import http
from odoo.http import request
from odoo.addons.website.controllers.form import WebsiteForm
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.addons.portal.controllers.portal import CustomerPortal
import logging

_logger = logging.getLogger(__name__)


class HelpdeskWebsiteForm(WebsiteForm):

    def _get_prefill_values(self):
        prefill = {}

        url_fields = ('phone', 'any_desk_address', 'kit_number', 'location_id',
                      'customer_name', 'email_from', 'quantity', 'logistic_phone',
                      'username', 'bank_account', 'kit_type_id')
        for field in url_fields:
            val = request.httprequest.args.get(field)
            if val not in (None, '', False):
                prefill[field] = val

        if request.env.user.id != request.env.ref('base.public_user').id:
            partner = request.env.user.partner_id
            user_data = {
                'customer_name': partner.name or '',
                'email_from': partner.email or '',
                'phone': partner.phone or '',
                'location_id': str(partner.location_id.id) if partner.location_id else '',
                'any_desk_address': getattr(partner, 'any_desk_address', '') or '',
                'kit_number': getattr(partner, 'kit_number', '') or '',
                'kit_type_id': str(partner.kit_type_id.id) if partner.kit_type_id else '',
                'username': getattr(partner, 'username', '') or '',
                'bank_account': getattr(partner, 'bank_account', '') or '',
            }
            prefill.update({k: v for k, v in user_data.items() if v})

        ticket_id = request.session.get('last_ticket_id')
        if not ticket_id:
            cookie_ticket = request.httprequest.cookies.get('helpdesk_last_ticket_id')
            if cookie_ticket and cookie_ticket.isdigit():
                ticket_id = int(cookie_ticket)

        if ticket_id and not request.env.user._is_public():
            ticket = request.env['ticket.helpdesk'].sudo().browse(ticket_id)
            if ticket.exists() and ticket.customer_id:
                ticket_data = {
                    'location_id': str(ticket.location_id.id) if ticket.location_id else '',
                    'customer_name': ticket.customer_name or '',
                    'email_from': ticket.email or '',
                    'phone': ticket.phone or '',
                    'any_desk_address': ticket.any_desk_address or '',
                    'kit_number': ticket.kit_number or '',
                    'kit_type_id': str(ticket.kit_type_id.id) if ticket.kit_type_id else '',
                    'username': ticket.username or '',
                    'bank_account': ticket.bank_account or '',
                }
                for k, v in ticket_data.items():
                    if not prefill.get(k):
                        prefill[k] = v

        return prefill

    # ────────────────────────────────────────────────
    #  Normal / NID /  Helpdesk Ticket Form
    # ────────────────────────────────────────────────
    @http.route(['/helpdesk/nid', '/helpdesk_ticket'], type='http', auth='user', website=True, sitemap=True)
    def helpdesk_nid_ticket_page(self, **kw):
        prefill = self._get_prefill_values()

        lang = request.env.context.get('lang', 'en_US')

        translations = {
            'am_ET': {
                'phone_digits': 'ስልክ ቁጥር በትክክል 10 አሃዝ መሆን አለበት።',
                'phone_start': 'ስልክ ቁጥር በ 0 መጀመር አለበት።',
                'bank_digits': 'የባንክ ሂሳብ ቁጥር በትክክል 13 አሃዝ መሆን አለበት።',
                'reg_digits': 'የምዝገባ ቁጥር በትክክል 29 አሃዝ መሆን አለበት።',
                'date_past': 'ቀን ያለፈ ሊሆን አይችልም።',
                'date_format': 'ልክ ያልሆነ የቀን ቅርጸት።',
                'quantity_positive': 'ብዛት ከዜሮ የሚበልጥ ኢንቲጀር መሆን አለበት።',
            },
            'om_ET': {
                'phone_digits': 'Lakkoofsi bilbilaa dijiitii 10 qabaachuu qaba.',
                'phone_start': 'Lakkoofsi bilbilaa 0n eegaluu qaba.',
                'bank_digits': 'Lakkoofsi herrega baankii dijiitii 13 qabaachuu qaba.',
                'reg_digits': 'Lakkoofsi galmee dijiitii 29 qabaachuu qaba.',
                'date_past': 'Guyyaan geejjibaa guyyaa darbe keessa ta\'uu hin danda\'u.',
                'date_format': 'Bifa guyyaa sirrii hin taane.',
                'quantity_positive': 'Baay\'inni lakkoofsa zeeroo olii ta\'uu qaba.',
            }
        }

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
                'location': 'ቦታ ይምረጡ',
                'problem_type': 'የችግር ዓይነት ይምረጡ',
                'category': 'ምድብ ይምረጡ',
                'anydesk': 'Anydesk address',
                'kit_number': 'የኪት ቁጥር',
                'kit_type': 'የኪት ዓይነት ይምረጡ',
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
                'location': 'Bakka filadhu',
                'problem_type': 'Gosa rakkinakeetii filadhu..',
                'category': '-- Ramaddii filadhu --',
                'anydesk': 'Anydesk address',
                'kit_number': 'Lakkoofsa kitii',
                'kit_type': 'Gosa kitii',
                'subject': 'Mataduree',
                'description': 'Rakkina kee guutummaatti ibsadhu...',
                'quantity': "Baay'ina (paakeejii)",
                'logistic_phone': 'Lakkoofsa bilbilaa',
                'device_name': 'Maqaa meeshaa',
                'officer_name': 'Maqaa ogeessaa',
                'transportation_date': 'Guyyaa geejjiba',
                'username': 'Maqaa fayyadamaa',
                'bank_account': 'Lakkoofsa akkaauntii baankii',
                'registration_number': 'Lakkoofsa galmee',
            }
        }.get(lang, {
            'customer_name': 'Your name',
            'email': 'name@otech.et',
            'phone': 'Phone number',
            'location': 'Select Location',
            'problem_type': 'Select Problem Type',
            'anydesk': 'Anydesk address',
            'kit_number': 'Kit Number',
            'kit_type': 'Select Kit Type',
            'subject': 'Brief summary',
            'category': 'Select category ',
            'description': 'Describe your issue in detail...',
            'quantity': 'Quantity',
            'logistic_phone': 'Phone Number',
            'device_name': 'Device Name',
            'officer_name': 'Officer Name',
            'transportation_date': 'Transportation Date',
            'username': 'Username',
            'registration_number': 'Registration Number',
        })

        values = {
            'prefill': prefill,
            'locations': request.env['ticket.location'].sudo().search([]),
            'types': request.env['helpdesk.type'].sudo().search([]),
            'kit_types': request.env['ticket.kit.type'].sudo().search([]),
            'categories': request.env['helpdesk.category'].sudo().search([('website_published', '=', True)]),
            'trans': current_trans,
            'ph': placeholders,
        }

        # Always normal form for NID/general support
        return request.render('odoo_website_helpdesk.ticket_form', values)

    # ────────────────────────────────────────────────
    #  Logistics / Supervisor Ticket Form
    # ────────────────────────────────────────────────
    @http.route('/helpdesk/logistics', type='http', auth='user', website=True, sitemap=True)
    def helpdesk_logistics_ticket_page(self, **kw):
        prefill = self._get_prefill_values()

        lang = request.env.context.get('lang', 'en_US')

        # Reuse the same translations and placeholders (you can customize if needed)
        translations = {
            'am_ET': {
                'phone_digits': 'ስልክ ቁጥር በትክክል 10 አሃዝ መሆን አለበት።',
                'phone_start': 'ስልክ ቁጥር በ 0 መጀመር አለበት።',
                'bank_digits': 'የባንክ ሂሳብ ቁጥር በትክክል 13 አሃዝ መሆን አለበት።',
                'reg_digits': 'የምዝገባ ቁጥር በትክክል 29 አሃዝ መሆን አለበት።',
                'date_past': 'ቀን ያለፈ ሊሆን አይችልም።',
                'date_format': 'ልክ ያልሆነ የቀን ቅርጸት።',
                'quantity_positive': 'ብዛት ከዜሮ የሚበልጥ ኢንቲጀር መሆን አለበት።',
            },
            'om_ET': {
                'phone_digits': 'Lakkoofsi bilbilaa dijiitii 10 qabaachuu qaba.',
                'phone_start': 'Lakkoofsi bilbilaa 0n eegaluu qaba.',
                'bank_digits': 'Lakkoofsi herrega baankii dijiitii 13 qabaachuu qaba.',
                'reg_digits': 'Lakkoofsi galmee dijiitii 29 qabaachuu qaba.',
                'date_past': 'Guyyaan geejjibaa guyyaa darbe keessa ta\'uu hin danda\'u.',
                'date_format': 'Bifa guyyaa sirrii hin taane.',
                'quantity_positive': 'Baay\'inni lakkoofsa zeeroo olii ta\'uu qaba.',
            }
        }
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
                'location': 'ቦታ ይምረጡ',
                'problem_type': 'የችግር ዓይነት ይምረጡ',
                'category': 'ምድብ ይምረጡ',
                'anydesk': 'Anydesk address',
                'kit_number': 'የኪት ቁጥር',
                'kit_type': 'የኪት ዓይነት ይምረጡ',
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
                'location': 'Bakka filadhu',
                'problem_type': 'Gosa rakkinakeetii filadhu..',
                'category': '-- Ramaddii filadhu --',
                'anydesk': 'Anydesk address',
                'kit_number': 'Lakkoofsa kitii',
                'kit_type': 'Gosa kitii',
                'subject': 'Mataduree',
                'description': 'Rakkina kee guutummaatti ibsadhu...',
                'quantity': "Baay'ina (paakeejii)",
                'logistic_phone': 'Lakkoofsa bilbilaa',
                'device_name': 'Maqaa meeshaa',
                'officer_name': 'Maqaa ogeessaa',
                'transportation_date': 'Guyyaa geejjiba',
                'username': 'Maqaa fayyadamaa',
                'bank_account': 'Lakkoofsa akkaauntii baankii',
                'registration_number': 'Lakkoofsa galmee',
            }
        }.get(lang, {
            'customer_name': 'Your name',
            'email': 'name@otech.et',
            'phone': 'Phone number',
            'location': 'Select Location',
            'problem_type': 'Select Problem Type',
            'anydesk': 'Anydesk address',
            'kit_number': 'Kit Number',
            'kit_type': 'Select Kit Type',
            'subject': 'Brief summary',
            'category': 'Select category ',
            'description': 'Describe your issue in detail...',
            'quantity': 'Quantity',
            'logistic_phone': 'Phone Number',
            'device_name': 'Device Name',
            'officer_name': 'Officer Name',
            'transportation_date': 'Transportation Date',
            'username': 'Username',
            'registration_number': 'Registration Number',
        })

        values = {
            'prefill': prefill,
            'locations': request.env['ticket.location'].sudo().search([]),
            'types': request.env['helpdesk.type'].sudo().search([]),
            'kit_types': request.env['ticket.kit.type'].sudo().search([]),
            'categories': request.env['helpdesk.category'].sudo().search([('website_published', '=', True)]),
            'trans': current_trans,
            'ph': placeholders,
        }


        return request.render('odoo_website_helpdesk.supervisor_ticket_form', values)
    # for rating customer rating the ticket,cloud,software,hardware,nid
    @http.route('/rating/<string:model_name>/<int:ticket_id>', type='http', auth="public", website=True, sitemap=False)
    def rating_page(self, model_name, ticket_id, **kw):
        allowed_models = ['ticket.helpdesk', 'ticket.helpdesk.cloud', 'ticket.helpdesk.software', 'ticket.helpdesk.hardware']
        if model_name not in allowed_models:
            return request.redirect('/my/tickets')

        TicketStub = request.env[model_name].sudo()
        ticket = TicketStub.browse(ticket_id)
        if not ticket.exists():
            return request.redirect('/my/tickets')

        return request.render('odoo_website_helpdesk.rating_form', {'ticket': ticket})

    @http.route('/rating/<string:model_name>/<int:ticket_id>/submit', type='http', auth="public", website=True, csrf=True)
    def submit_rating(self, model_name, ticket_id, **post):
        allowed_models = ['ticket.helpdesk', 'ticket.helpdesk.cloud', 'ticket.helpdesk.software', 'ticket.helpdesk.hardware']
        if model_name not in allowed_models:
            return request.redirect('/my/tickets')

        TicketStub = request.env[model_name].sudo()
        ticket = TicketStub.browse(ticket_id)
        if not ticket.exists():
            return request.redirect('/my/tickets')

        ticket.write({
            'rating': post.get('rating'),
            'rating_comment': post.get('message'),
        })

        return request.render('odoo_website_helpdesk.rating_thanks')

class CustomSignup(AuthSignupHome):

    def _get_translations(self):
        lang = request.env.context.get('lang', 'en_US')

        placeholders = {
            'am_ET': {
                'name': 'ሙሉ ስምዎ',
                'login': 'ኢሜይልዎ',
                'username': 'የተጠቃሚ ስም (NID)',
                'phone': 'ስልክ ቁጥር',
                'bank_account': 'የባንክ ሂሳብ ቁጥር ',
                'location': 'ቦታ ይምረጡ',
                'anydesk': 'Anydesk',
                'kit_number': 'የኪት ቁጥር (KIT-00123)',
                'password': 'የይለፍ ቃል',
                'confirm_password': 'የይለፍ ቃል ያረጋግጡ',
                'kit_type': 'Kit type ይምረጡ ',
            },
            'om_ET': {
                'name': 'Maqaa guutuu',
                'login': 'Imeelii kee',
                'username': 'Maqaa fayyadamaa (NID)',
                'phone': 'Lakkoofsa bilbilaa',
                'bank_account': 'Lakkoofsa akkaauntii baankii',
                'location': 'Bakka filadhu',
                'anydesk': 'Anydesk',
                'kit_number': 'Lakkoofsa kitii',
                'password': 'Jecha darbinsaa',
                'confirm_password': 'Jecha darbinsaa mirkaneessi',
                'kit_type': 'Kit type Filadhaa',
            }
        }.get(lang, {
            'name': 'Full Name',
            'login': 'you@company.com',
            'username': 'Username (NID)',
            'phone': 'Phone Number',
            'bank_account': 'Bank Account',
            'location': '-- Select Location --',
            'anydesk': 'anydesk address',
            'kit_number': 'Kit Number',
            'password': 'Password',
            'confirm_password': 'Confirm Password',
            'kit_type': '--Select kit type -- ',
        })

        translations = {
            'am_ET': {
                'password_mismatch': 'የይለፍ ቃሎች አይገጣጠሙም',
                'phone_digits': 'ስልክ ቁጥር በትክክል 10 አሃዝ መሆን አለበት',
                'phone_start': 'ስልክ ቁጥር በ 0 መጀመር አለበት',
                'bank_digits': 'የባንክ ሂሳብ በትክክል 13 አሃዝ መሆን አለበት',
            },
            'om_ET': {
                'password_mismatch': 'Jecha darbiinsaa wal hin madaalu',
                'phone_digits': 'Lakkoofsi bilbilaa dijiitii 10 qabaachuu qaba',
                'phone_start': 'Lakkoofsi bilbilaa 0n eegaluu qaba',
                'bank_digits': 'Lakkoofsi baankii dijiitii 13 qabaachuu qaba',
            }
        }.get(lang, {
            'password_mismatch': 'Passwords do not match',
            'phone_digits': 'Phone must be exactly 10 digits',
            'phone_start': 'Phone must start with 0',
            'bank_digits': 'Bank account must be exactly 13 digits',
        })

        # Add UI Translations (Headers, Labels, Buttons)
        ui_translations = {
            'am_ET': {
                'header_signup': 'መለያ ይፍጠሩ',
                'header_profile': 'መገለጫዎን ያዘምኑ',
                'sub_signup': 'በሺዎች የሚቆጠሩ ተጠቃሚዎችን ይቀላቀሉ',
                'sub_profile': 'መረጃዎ ትክክለኛ እና ወቅታዊ ያድርጉ',
                'label_name': 'ሙሉ ስም',
                'label_email': 'ኢሜይል አድራሻ',
                'label_phone': 'ስልክ ቁጥር',
                'label_username': 'የተጠቃሚ ስም (NID)',
                'label_bank': 'የባንክ ሂሳብ ቁጥር',
                'label_location': 'ቦታ',
                'label_anydesk': 'AnyDesk አድራሻ',
                'label_kit': 'የኪት ቁጥር',
                'label_kit_type': 'የኪት ዓይነት',
                'label_password': 'የይለፍ ቃል',
                'label_confirm': 'የይለፍ ቃል ያረጋግጡ',
                'btn_signup': 'መለያ ይፍጠሩ',
                'btn_update': 'ለውጦችን ያስቀምጡ',
                'btn_back': 'ወደ ቲኬቶች ተመለስ',
                'text_already': 'መለያ አለዎት?',
                'link_signin': 'እዚህ ይግቡ',
            },
            'om_ET': {
                'header_signup': 'Akkaawuntii Uumi',
                'header_profile': 'Piroofailii kee haaromsi',
                'sub_signup': 'Fayyadamtoota NID kumaatamatti idaa\'amaa',
                'sub_profile': 'Odeeffannoo kee sirrii fi kan yeroo ammaa ta\'uu mirkaneessi',
                'label_name': 'Maqaa Guutuu',
                'label_email': 'Teessoo Imeelii',
                'label_phone': 'Lakkoofsa Bilbilaa',
                'label_username': 'Maqaa Fayyadamaa (NID)',
                'label_bank': 'Lakkoofsa Herrega Baankii',
                'label_location': 'Bakka',
                'label_anydesk': 'Teessoo AnyDesk',
                'label_kit': 'Lakkoofsa Kitii',
                'label_kit_type': 'Gosa Kitii',
                'label_password': 'Jecha Darbiinsaa',
                'label_confirm': 'Jecha Darbiinsaa Mirkaneessi',
                'btn_signup': 'Akkaawuntii Uumi',
                'btn_update': 'Jijjiirama Galchi',
                'btn_back': 'Gara Tikkeettiitti Deebi\'i',
                'text_already': 'Duraan akkaawuntii qabduu?',
                'link_signin': 'As seeni',
            }
        }.get(lang, {
            'header_signup': 'Create Your Account',
            'header_profile': 'Update Your Profile',
            'sub_signup': 'Join thousands of users getting instant support',
            'sub_profile': 'Keep your information accurate and up to date',
            'label_name': 'Full Name',
            'label_email': 'Email Address',
            'label_phone': 'Phone Number',
            'label_username': 'Username (NID)',
            'label_bank': 'Bank Account (13 digits)',
            'label_location': 'Location',
            'label_anydesk': 'AnyDesk Address',
            'label_kit': 'Kit Number',
            'label_kit_type': 'Kit Type',
            'label_password': 'Password',
            'label_confirm': 'Confirm Password',
            'btn_signup': 'Create Account',
            'btn_update': 'Save Changes',
            'btn_back': 'Back to Tickets',
            'text_already': 'Already have an account?',
            'link_signin': 'Sign in here',
        })

        return {
            'ph': placeholders,
            'trans': translations,
            'ui': ui_translations,
            'locations': request.env['ticket.location'].sudo().search([], order='name'),
            'kit_types': request.env['ticket.kit.type'].sudo().search([], order='name'),
        }

    @http.route('/web/signup', type='http', auth="public", website=True, sitemap=False)
    def web_auth_signup(self, *args, **kw):
        # Let Odoo handle the signup (validation, user creation, login, redirect...)
        response = super().web_auth_signup(*args, **kw)

        # Only proceed if signup was SUCCESSFUL → user is now logged in
        if request.env.user.id != request.env.ref('base.public_user').id:
            partner = request.env.user.partner_id

            # Safely convert Many2one fields to int
            def to_id(val):
                return int(val) if val and str(val).isdigit() else False

            partner.sudo().write({
                'location_id': to_id(request.params.get('location_id')),
                'any_desk_address': request.params.get('any_desk_address') or False,
                'kit_number': request.params.get('kit_number') or False,
                'kit_type_id': to_id(request.params.get('kit_type_id')),
                'username': request.params.get('username') or False,
                'bank_account': request.params.get('bank_account') or False,
                'phone': request.params.get('phone') or partner.phone or False,
            })
            if hasattr(request, 'future_response'):
                request.future_response.set_cookie(
                    'helpdesk_last_ticket_id', '', max_age=0, httponly=True
                )

        # translations (for error re-render or first load)
        if hasattr(response, 'qcontext'):
            response.qcontext.update(self._get_translations())

        return response
 
class CustomCustomerPortal(CustomerPortal):

    @http.route(
        ['/my/profile', '/my/profile/page/<int:page>'],
        type='http',
        auth="user",
        website=True,
        csrf=True,
        sitemap=False,
    )
    def my_account(self, page=1, success=None, **post):
        partner = request.env.user.partner_id
        user = request.env.user  # The actual res.users record

        # Get language for placeholders
        lang = request.env.context.get('lang', 'en_US')
        placeholders = {
            'am_ET': {
                'username': 'የተጠቃሚ ስም (NID)',
                'phone': 'ስልክ ቁጥር',
                'bank_account': 'የባንክ ሂሳብ ቁጥር (13 አሃዝ)',
                'location': 'ቦታ ይምረጡ',
                'anydesk': 'Anydesk address አስገቡ',
                'kit_number': 'የኪት ቁጥር (KIT-00123)',
                'kit_type': 'የኪት ዓይነት ይምረጡ',
                'name': '-- ስምህን አስገባ--',
                'email': 'ኢሜልዎን እዚህ ያስገቡ',
                'password': 'አዲስ የይለፍ ቃል',
                'confirm_password': 'የይለፍ ቃል ያረጋግጡ',
            },
            'om_ET': {
                'username': 'Maqaa fayyadamaa (NID)',
                'phone': 'Lakkoofsa bilbilaa',
                'bank_account': 'Lakkoofsa akkaauntii baankii',
                'location': 'Bakka filadhaa',
                'anydesk': 'Anydesk address guutaa',
                'kit_number': 'Lakkoofsa kitii',
                'kit_type': 'Kit type Filadhaa',
                'name': 'Maqaa asitti guuti',
                'email': 'Imeelii kee asitti guuti ',
                'password': 'Jecha darbiinsaa guuti',
                'confirm_password': 'Jecha darbiinsaa mirkaneessi',
            }
        }.get(lang, {
            'username': 'Username (NID)',
            'phone': 'Phone Number',
            'bank_account': 'Bank Account',
            'location': 'Select Location',
            'anydesk': '123 456 789',
            'kit_number': 'Kit Number',
            'kit_type': 'Select Kit Type',
            'name': 'Enter Your name here ',
            'email': 'Enter Your Email here ',
            'password': 'New Password',
            'confirm_password': 'Confirm New Password',
        })

        ui_translations = {
            'am_ET': {
                'header_profile': 'መገለጫዎን ያዘምኑ',
                'sub_profile': 'መረጃዎ ትክክለኛ እና ወቅታዊ ያድርጉ',
                'label_name': 'ሙሉ ስም',
                'label_email': 'ኢሜይል አድራሻ',
                'label_phone': 'ስልክ ቁጥር',
                'label_username': 'የተጠቃሚ ስም (NID)',
                'label_bank': 'የባንክ ሂሳብ ቁጥር',
                'label_location': 'ቦታ',
                'label_anydesk': 'AnyDesk አድራሻ',
                'label_kit': 'የኪት ቁጥር',
                'label_kit_type': 'የኪት ዓይነት',
                'label_password': 'የይለፍ ቃል',
                'label_confirm': 'የይለፍ ቃል ያረጋግጡ',
                'btn_update': 'ለውጦችን ያስቀምጡ',
                'btn_back': 'ወደ ቲኬቶች ተመለስ',
            },
            'om_ET': {
                'header_profile': 'Piroofailii kee haaromsi',
                'sub_profile': 'Odeeffannoo kee sirrii fi kan yeroo ammaa ta\'uu mirkaneessi',
                'label_name': 'Maqaa Guutuu',
                'label_email': 'Teessoo Imeelii',
                'label_phone': 'Lakkoofsa Bilbilaa',
                'label_username': 'Maqaa Fayyadamaa (NID)',
                'label_bank': 'Lakkoofsa Herrega Baankii',
                'label_location': 'Bakka',
                'label_anydesk': 'Teessoo AnyDesk',
                'label_kit': 'Lakkoofsa Kitii',
                'label_kit_type': 'Gosa Kitii',
                'label_password': 'Jecha Darbiinsaa',
                'label_confirm': 'Jecha Darbiinsaa Mirkaneessi',
                'btn_update': 'Jijjiirama Galchi',
                'btn_back': 'Gara Tikeetiitti Deebi\'i',
            }
        }.get(lang, {
            'header_profile': 'Update Your Profile',
            'sub_profile': 'Keep your information accurate and up to date',
            'label_name': 'Full Name',
            'label_email': 'Email Address',
            'label_phone': 'Phone Number',
            'label_username': 'Username (NID)',
            'label_bank': 'Bank Account (13 digits)',
            'label_location': 'Location',
            'label_anydesk': 'AnyDesk Address',
            'label_kit': 'Kit Number',
            'label_kit_type': 'Kit Type',
            'label_password': 'Password',
            'label_confirm': 'Confirm Password',
            'btn_update': 'Save Changes',
            'btn_back': 'Back to Tickets',
        })

        values = {
            'partner': partner,
            'locations': request.env['ticket.location'].sudo().search([], order='name'),
            'kit_types': request.env['ticket.kit.type'].sudo().search([], order='name'),
            'success': request.params.get('success'),
            'error': request.params.get('error'),
            'ph': placeholders,
            'ui': ui_translations,
        }

        if post:
            def to_int(v):
                try:
                    return int(v) if v else False
                except:
                    return False

            try:
                new_email = post.get('email')
                new_password = post.get('password')
                confirm_password = post.get('confirm_password')

                write_vals = {
                    'name': post.get('name') or partner.name,
                    'email': new_email or partner.email,
                    'phone': post.get('phone') or False,
                    'username': post.get('username') or False,
                    'bank_account': post.get('bank_account') or False,
                    'location_id': to_int(post.get('location_id')),
                    'any_desk_address': post.get('any_desk_address') or False,
                    'kit_number': post.get('kit_number') or False,
                    'kit_type_id': to_int(post.get('kit_type_id')),
                }

                # Update partner
                partner.sudo().write(write_vals)

                # === Critical: Update user's login field ===
                if new_email and new_email != user.login:
                    user.sudo().write({'login': new_email})

                # === Change password if provided and matches ===
                if new_password or confirm_password:
                    if new_password != confirm_password:
                        raise ValueError("Passwords do not match.")
                    if len(new_password) < 6:
                        raise ValueError("Password must be at least 6 characters.")
                    user.sudo().write({'password': new_password})

                return request.redirect('/my/profile?success=1')
            except Exception as e:
                values['error'] = str(e)

        return request.render('odoo_website_helpdesk.update_profile_page', values)
   
class WebsiteFormInherit(WebsiteForm):
    def _handle_website_form(self, model_name, **kwargs):
        if model_name == 'ticket.helpdesk':
            lowest_stage = request.env['ticket.stage'].sudo().search([], order='sequence asc', limit=1)
            if not lowest_stage:
                return json.dumps({'error': "No stage found."})

            # === Partner Handling  ===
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