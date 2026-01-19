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
        Hardware = request.env['ticket.helpdesk.hardware'].sudo()

        # Fetch all
        t1 = Tickets.search([('customer_id', '=', partner.id)])
        t2 = Cloud.search([('customer_id', '=', partner.id)])
        t3 = Software.search([('customer_id', '=', partner.id)])
        
        # Hardware: Allow Creator (User) to see tickets even if Customer is different (e.g. Sales Person)
        if request.env.user.partner_id.id == partner.id:
            # Viewing my own tickets: Show if I am Customer OR I am Creator
            t4 = Hardware.search(['|', ('customer_id', '=', partner.id), ('user_id', '=', request.env.user.id)])
        else:
            # Viewing someone else (standard behavior): Show if they are Customer
            t4 = Hardware.search([('customer_id', '=', partner.id)])

        # Combine and sort by create_date desc
        all_tickets = list(t1) + list(t2) + list(t3) + list(t4)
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

    # Unified Ticket detail route for ALL ticket types,NID ,Software,Cloud
    @http.route([
        '/my/tickets/<int:ticket_id>',
        '/my/tickets/cloud/<int:ticket_id>',
        '/my/tickets/software/<int:ticket_id>',
         '/my/tickets/hardware/<int:ticket_id>',  
    ], type='http', auth="user", website=True)
    def portal_ticket_detail_unified(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        user = request.env.user
        ticket = None
        
        # Parse the URL path to determine which model to search first
        request_path = request.httprequest.path
        
        # Determine model search priority based on URL path
        if '/my/tickets/software/' in request_path:
            # Software ticket URL - search software model first
            model_search_order = [
                'ticket.helpdesk.software',
                'ticket.helpdesk.hardware',
                'ticket.helpdesk.cloud',
                'ticket.helpdesk',
            ]
        elif '/my/tickets/cloud/' in request_path:
            # Cloud ticket URL - search cloud model first
            model_search_order = [
                'ticket.helpdesk.cloud',
                'ticket.helpdesk.hardware',
                'ticket.helpdesk.software',
                'ticket.helpdesk',
            ]
        elif '/my/tickets/hardware/' in request_path:
            # Hardware ticket URL - search hardware model first
            model_search_order = [
                'ticket.helpdesk.hardware',
                'ticket.helpdesk.cloud',
                'ticket.helpdesk.software',
                'ticket.helpdesk',
            ]
        else:
            # NID ticket URL (/my/tickets/<id>) - search base model first
            model_search_order = [
                'ticket.helpdesk',
                'ticket.helpdesk.hardware',
                'ticket.helpdesk.cloud',
                'ticket.helpdesk.software',
            ]
        
        # Search models in priority order
        for model_name in model_search_order:
            TicketModel = request.env[model_name].sudo()
            candidate = TicketModel.browse(ticket_id)
            if candidate.exists():
                # Hardware tickets: Allow access if user is customer OR creator
                if model_name == 'ticket.helpdesk.hardware':
                    if candidate.customer_id == partner or candidate.user_id == user:
                        ticket = candidate
                        break
                # Other tickets: Standard customer check
                elif candidate.customer_id == partner:
                    ticket = candidate
                    break

        if not ticket:
            return request.redirect('/my/tickets')
        
        # Ensure access token exists for portal chatter
        if not ticket.access_token:
            ticket.sudo()._portal_ensure_token()

        # To Force the same template for all types 
        return request.render("odoo_website_helpdesk.portal_ticket_details", {
            'ticket': ticket,
            'details': ticket,  # optional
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


class CloudTicketPortal(http.Controller):

    @http.route('/my/tickets/cloud/<int:ticket_id>/resolve', type='http', auth="user", website=True)
    def cloud_ticket_customer_resolve(self, ticket_id, **kw):
        ticket = request.env['ticket.helpdesk.cloud'].sudo().browse(ticket_id)
        if not ticket or ticket.customer_id != request.env.user.partner_id:
            return request.redirect('/my/tickets')

        ticket.action_customer_resolve()
        request.env.cr.commit()  # important when using sudo + redirect
        return request.redirect(f'/my/tickets/cloud/{ticket_id}')