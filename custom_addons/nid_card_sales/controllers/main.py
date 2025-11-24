from odoo import http, _
from odoo.http import request
from odoo.addons.website_sale.controllers.main import WebsiteSale
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.exceptions import UserError

class NidAuthSignupHome(AuthSignupHome):
    
    def get_auth_signup_qcontext(self):
        qcontext = super().get_auth_signup_qcontext()
        qcontext['phone'] = request.params.get('phone')
        return qcontext

    def do_signup(self, qcontext):
        """ Shared helper that creates a res.partner out of a token """
        values = {key: qcontext.get(key) for key in ('login', 'name', 'password', 'phone')}
        if not values:
            raise UserError(_("The form was not properly filled in."))
        if values.get('password') != qcontext.get('confirm_password'):
            raise UserError(_("Passwords do not match; please retype them."))
        
        if not request.params.get('terms_agreed'):
             raise UserError(_("You must agree to the Terms and Conditions."))

        supported_lang_codes = [code for code, _ in request.env['res.lang'].get_installed()]
        lang = request.context.get('lang', '').split('_')[0]
        if lang in supported_lang_codes:
            values['lang'] = lang
            
        self._signup_with_values(qcontext.get('token'), values)
        request.env.cr.commit()

class NidCardSales(WebsiteSale):
    
    @http.route(['/card_print'], type='http', auth="public", website=True)
    def card_print(self, **kwargs):
        product = request.env.ref('nid_card_sales.product_id_card')
        return request.render("nid_card_sales.card_print_page", {
            'product': product,
        })

    @http.route(['/shop/checkout'], type='http', auth="public", website=True, sitemap=False)
    def shop_checkout(self, **post):
        if not request.session.uid:
            return request.redirect('/web/login?redirect=/shop/checkout')
            
        # If logged in, we skip the standard checkout page and go to our custom billing details
        return request.redirect('/shop/billing_details')

    @http.route(['/shop/billing_details'], type='http', auth="user", website=True)
    def billing_details(self, **kwargs):
        order = request.website.sale_get_order()
        if not order or order.state != 'draft':
            return request.redirect('/shop')
            
        partner = request.env.user.partner_id
        
        values = {
            'website_sale_order': order,
            'partner': partner,
        }
        return request.render("nid_card_sales.billing_details_page", values)

    @http.route(['/shop/proceed'], type='http', auth="user", website=True)
    def shop_proceed(self, **kwargs):
        return request.redirect('/')

