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

    # Keep your optimized /my/tickets routes (with cloud support)
    def _get_ticket_model(self):
        partner = request.env.user.partner_id
        if partner.support_type == 'cloud':
            return request.env['ticket.helpdesk.cloud'].sudo()
        elif partner.support_type == 'software':
            return request.env['ticket.helpdesk.software'].sudo()
        else:
            return request.env['ticket.helpdesk'].sudo()

    def _get_tickets_domain(self):
        return [('customer_id', '=', request.env.user.partner_id.id)]

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'ticket_count' in counters:
            values['ticket_count'] = self._get_ticket_model().search_count(self._get_tickets_domain())
        return values

    @http.route(['/my/tickets', '/my/tickets/page/<int:page>'], type='http', auth="user", website=True)
    def portal_my_tickets(self, page=1, **kw):
        ticket_obj = self._get_ticket_model()
        domain = self._get_tickets_domain()

        ticket_count = ticket_obj.search_count(domain)
        page_size = 10
        pager = request.website.pager(
            url='/my/tickets',
            total=ticket_count,
            page=page,
            step=page_size,
            scope=7,
            url_args=kw,
        )

        tickets = ticket_obj.search(
            domain,
            limit=page_size,
            offset=(page - 1) * page_size,
            order='create_date DESC'
        )

        if tickets:
            tickets.mapped('stage_id.name')
            tickets.mapped('assigned_user_id.name')
            tickets.mapped('severity')

        values = {
            'tickets': tickets,
            'pager': pager,
            'page_name': 'ticket',
            'default_url': '/my/tickets',
        }
        return request.render("odoo_website_helpdesk.portal_my_tickets", values)

    @http.route(['/my/tickets/<int:ticket_id>'], type='http', auth="user", website=True)
    def portal_ticket_details(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        ticket_obj = self._get_ticket_model()

        ticket = ticket_obj.browse(ticket_id)
        if not ticket.exists() or ticket.customer_id != partner:
            return request.redirect('/my/tickets')

        values = {
            'ticket': ticket,
            'details': ticket,
            'page_name': 'ticket',
        }
        return request.render("odoo_website_helpdesk.portal_ticket_details", values)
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