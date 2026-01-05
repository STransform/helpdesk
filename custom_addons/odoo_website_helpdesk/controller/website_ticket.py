from odoo.addons.portal.controllers.portal import CustomerPortal
from odoo.http import request
from odoo import http


class CloudAwareCustomerPortal(CustomerPortal):

    @http.route(['/my', '/my/home'], type='http', auth="user", website=True)
    def home(self, **kw):
        """
        Override the default portal home page.
        Redirect cloud users directly to their dashboard.
        """
        user = request.env.user
        partner = user.partner_id

        if partner and partner.support_type == 'cloud':
            # Redirect to Cloud Dashboard client action ONLY for internal users
            if user.has_group('base.group_user'):
                return request.redirect('/web')
            # Cloud Portal Users stay on /my/home (or we could redirect to /my/tickets)
            
        if partner and partner.support_type == 'software':
             if user.has_group('base.group_user'):
                return request.redirect('/web')

        # For non-cloud users, show normal portal home
        return super(CloudAwareCustomerPortal, self).home(**kw)

    # Combined fetch for all ticket types
    def _fetch_all_tickets(self, partner):
        Tickets = request.env['ticket.helpdesk'].sudo()
        Cloud = request.env['ticket.helpdesk.cloud'].sudo()
        Software = request.env['ticket.helpdesk.software'].sudo()

        # Fetch all
        t1 = Tickets.search([('customer_id', '=', partner.id)])
        t2 = Cloud.search([('customer_id', '=', partner.id)])
        t3 = Software.search([('customer_id', '=', partner.id)])

        # Combine and sort by create_date desc
        all_tickets = list(t1) + list(t2) + list(t3)
        return sorted(all_tickets, key=lambda x: x.create_date or '', reverse=True)

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'ticket_count' in counters:
            partner = request.env.user.partner_id
            tickets = self._fetch_all_tickets(partner)
            values['ticket_count'] = len(tickets)
        return values

    @http.route(['/my/tickets', '/my/tickets/page/<int:page>'], type='http', auth="user", website=True)
    def portal_my_tickets(self, page=1, **kw):
        partner = request.env.user.partner_id
        all_tickets = self._fetch_all_tickets(partner)
        
        ticket_count = len(all_tickets)
        page_size = 10
        pager = request.website.pager(
            url='/my/tickets',
            total=ticket_count,
            page=page,
            step=page_size,
            scope=7,
            url_args=kw,
        )

        # Custom pagination on list
        offset = (page - 1) * page_size
        tickets = all_tickets[offset : offset + page_size]

        values = {
            'tickets': tickets,
            'pager': pager,
            'page_name': 'ticket',
            'default_url': '/my/tickets',
        }
        return request.render("odoo_website_helpdesk.portal_my_tickets", values)

    # NID Ticket Details
    @http.route(['/my/tickets/<int:ticket_id>'], type='http', auth="user", website=True)
    def portal_ticket_details(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        ticket = request.env['ticket.helpdesk'].sudo().browse(ticket_id)
        if not ticket.exists() or ticket.customer_id != partner:
             return request.redirect('/my/tickets')

        return request.render("odoo_website_helpdesk.portal_ticket_details", {
            'ticket': ticket,
            'details': ticket,
            'page_name': 'ticket',
        })

    # Cloud Ticket Details
    @http.route(['/my/tickets/cloud/<int:ticket_id>'], type='http', auth="user", website=True)
    def portal_ticket_details_cloud(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        ticket = request.env['ticket.helpdesk.cloud'].sudo().browse(ticket_id)
        if not ticket.exists() or ticket.customer_id != partner:
             return request.redirect('/my/tickets')

        return request.render("odoo_website_helpdesk.portal_ticket_details", {
            'ticket': ticket,
            'details': ticket,
            'page_name': 'ticket',
        })

    # Software Ticket Details
    @http.route(['/my/tickets/software/<int:ticket_id>'], type='http', auth="user", website=True)
    def portal_ticket_details_software(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        ticket = request.env['ticket.helpdesk.software'].sudo().browse(ticket_id)
        if not ticket.exists() or ticket.customer_id != partner:
             return request.redirect('/my/tickets')

        return request.render("odoo_website_helpdesk.portal_ticket_details", {
            'ticket': ticket,
            'details': ticket,
            'page_name': 'ticket',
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