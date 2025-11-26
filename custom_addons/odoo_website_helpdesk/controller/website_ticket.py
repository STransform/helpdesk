
from odoo import http
from odoo.http import request


class WebsiteDesk(http.Controller):
    @http.route(['/helpdesk_ticket'], type='http', auth="public", website=True, sitemap=True)
    def helpdesk_ticket(self, **kwargs):
        types      = request.env['helpdesk.type'].sudo().search([])
        categories = request.env['helpdesk.category'].sudo().search([])
        products   = request.env['product.template'].sudo().search([])
        locations  = request.env['ticket.location'].sudo().search([])
        kit_types  = request.env['ticket.kit.type'].sudo().search([])

        # --------------------------------------------------------------
        #  PRE-FILL FROM LAST TICKET (logged-in OR public via cookie)
        # --------------------------------------------------------------
        prefill = {}
        partner = request.env.user.partner_id

        # 1. Logged-in user
        if partner and partner.id != request.env.ref('base.public_partner').id:
            domain = [('customer_id', '=', partner.id)]
        else:
            # 2. Public user – try to get from session (cookie)
            ticket_id = request.session.get('last_ticket_id')
            if ticket_id:
                domain = [('id', '=', ticket_id)]
            else:
                domain = []

        if domain:
            last_ticket = request.env['ticket.helpdesk'].sudo().search(domain, order='create_date DESC', limit=1)
            if last_ticket:
                prefill = {
                    'phone'            : last_ticket.phone or '',
                    'location_id'      : str(last_ticket.location_id.id) if last_ticket.location_id else '',
                    'any_desk_address' : last_ticket.any_desk_address or '',
                    'kit_number'       : last_ticket.kit_number or '',
                }

        # --------------------------------------------------------------
        #  core categories
        # --------------------------------------------------------------
        try:
            request.env['ticket.helpdesk'].sudo().ensure_core_categories_exist()
        except Exception:
            pass

        values = {
            'types'          : types,
            'categories'     : categories,
            'product_website': products,
            'locations'      : locations,
            'kit_types'      : kit_types,
            'prefill'        : prefill,
        }
        
        # Check if user is a Supervisor
        is_supervisor = request.env.user.has_group('odoo_website_helpdesk.helpdesk_user')

        if is_supervisor:
            return request.render('odoo_website_helpdesk.supervisor_ticket_form', values)
            
        return request.render('odoo_website_helpdesk.ticket_form', values)

    @http.route(['/rating/<int:ticket_id>'], type='http', auth="public",
                website=True, sitemap=True)
    def rating(self, ticket_id):
        """Show rating form for a ticket."""
        ticket = request.env['ticket.helpdesk'].browse(ticket_id)
        return request.render('odoo_website_helpdesk.rating_form', {'ticket': ticket.id})

    @http.route(['/rating/<int:ticket_id>/submit'], type='http', auth="user",
                website=True, csrf=False, sitemap=True)
    def rating_backend(self, ticket_id, **post):
        """Save customer rating."""
        ticket = request.env['ticket.helpdesk'].browse(ticket_id)
        ticket.write({
            'customer_rating': post['rating'],
            'review': post['message'],
        })
        return request.render('odoo_website_helpdesk.rating_thanks')

    @http.route(['/my/tickets', '/my/tickets/page/<int:page>'],
                type='http', auth='user', website=True)
    def portal_my_tickets(self, page=1, **kw):
        """Portal: list of customer's tickets with pagination."""
        partner = request.env.user.partner_id
        ticket_obj = request.env['ticket.helpdesk'].sudo()

        domain = [('customer_id', '=', partner.id)]
        total = ticket_obj.search_count(domain)

        page_size = 5
        pager = request.website.pager(
            url='/my/tickets',
            total=total,
            page=page,
            step=page_size,
            scope=7,
            url_args=kw,
        )

        tickets = ticket_obj.search(
            domain,
            offset=(page - 1) * page_size,
            limit=page_size,
            order='create_date DESC',
        )

        return request.render('odoo_website_helpdesk.portal_my_tickets', {
            'tickets': tickets,
            'pager': pager,
        })

    @http.route(['/faq'], type='http', auth="public", website=True, sitemap=True)
    def faq_page(self, search='', category_id=False, **kw):
        """Public FAQ page – search only, no categories, no sequence."""
        faq_obj = request.env['helpdesk.faq'].sudo()

        # Only public FAQs
        domain = [('public', '=', True)]

        # Search filter
        if search:
            domain += [('name', 'ilike', search)]
        faqs = faq_obj.search(domain, order='id DESC') 

        values = {
            'faqs': faqs,
            'categories': [],
            'search': search,
            'selected_category': None,
        }
        return request.render('odoo_website_helpdesk.faq_template', values)