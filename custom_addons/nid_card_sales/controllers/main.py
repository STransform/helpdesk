from odoo import http, _
from odoo.http import request
from odoo.addons.website_sale.controllers.main import WebsiteSale
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)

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

    @http.route(['/custom/proceed_to_telebirr'], type='http', auth="user", website=True, csrf=False)
    def proceed_to_telebirr(self, **kwargs):
        order = request.website.sale_get_order()
        if not order:
            return request.redirect('/shop')

        # Telebirr Credentials
        BASE_URL = "https://196.188.120.3:38443/apiaccess/payment/gateway"
        WEB_BASE_URL = "https://developerportal.ethiotelebirr.et:38443/payment/web/pagegate"
        FABRIC_APP_ID = "c4182ef8-9249-458a-985e-06d191f4d505"
        APP_SECRET = "fad0f06383c6297f545876694b974599"
        MERCHANT_APP_ID = "1493549574016007"
        MERCHANT_CODE = "0917436690" # Merchant Phone Number if using payee_identifier_type="01"

        req = {
            "title": "ID Card Payment",
            "amount": str(order.amount_total),
            "order_id": order.name
        }

        # Construct Notify URL
        notify_url = request.httprequest.host_url + "custom/telebirr_notify"

        try:
            from odoo.addons.nid_card_sales.utils.telebirr_service import CreateOrderService
            
            service = CreateOrderService(
                req=req,
                BASE_URL=BASE_URL,
                fabricAppId=FABRIC_APP_ID,
                appSecret=APP_SECRET,
                merchantAppId=MERCHANT_APP_ID,
                merchantCode=MERCHANT_CODE,
                notify_url=notify_url
            )
            
            raw_request = service.createOrder()
            
            # Construct Redirect URL
            redirect_url = f"{WEB_BASE_URL}?{raw_request}&version=1.0&trade_type=Checkout"
            
            return request.redirect(redirect_url)
            
        except Exception as e:
            request.env.cr.rollback()
            # Log the error
            _logger.error(f"Telebirr Payment Error: {str(e)}")
            # Raise a user friendly error
            raise UserError(f"Payment Error: {str(e)}")

    @http.route(['/custom/telebirr_notify'], type='json', auth="public", methods=['POST'], csrf=False)
    def telebirr_notify(self, **kwargs):
        # Telebirr sends JSON body
        data = request.jsonrequest
        # TODO: Verify signature
        
        out_trade_no = data.get('out_trade_no') # This is our merch_order_id (Order Name)
        trade_status = data.get('trade_status')
        
        if out_trade_no and trade_status == 'Completed': # Check exact status string from docs
             # Find order
             order = request.env['sale.order'].sudo().search([('name', '=', out_trade_no)], limit=1)
             if order:
                 # Create transaction or mark as paid
                 # For simplicity, we can confirm the order or set a flag
                 # Assuming we want to mark it as paid/done
                 # We should create a payment transaction usually, but user asked to "update order status"
                 # Let's try to confirm the order if it's in draft/sent
                 if order.state in ['draft', 'sent']:
                     order.action_confirm()
                 
                 # Log the payment
                 order.message_post(body=f"Telebirr Payment Received. Data: {str(data)}")
                 
        return {"code": 0, "msg": "success"}

