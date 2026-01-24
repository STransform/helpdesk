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
        page_size = 5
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

    # Unified Ticket detail route for ALL ticket types
    @http.route([
        '/my/tickets/<int:ticket_id>',
        '/my/tickets/nid/<int:ticket_id>',
        '/my/tickets/cloud/<int:ticket_id>',
        '/my/tickets/software/<int:ticket_id>',
        '/my/tickets/hardware/<int:ticket_id>',  
    ], type='http', auth="user", website=True)
    def portal_ticket_detail_unified(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        user = request.env.user
        ticket = None
        
        # Parse the URL path to determine which model to search
        request_path = request.httprequest.path
        path_segments = request_path.split('/')
        
        # STRICT HANDLING: Type-specific URLs search ONLY their specific model
        if 'software' in path_segments and 'tickets' in path_segments:
            # Software-specific URL - ONLY search software model
            model_search_order = ['ticket.helpdesk.software']
            
        elif 'cloud' in path_segments and 'tickets' in path_segments:
            # Cloud-specific URL - ONLY search cloud model
            model_search_order = ['ticket.helpdesk.cloud']
            
        elif 'hardware' in path_segments and 'tickets' in path_segments:
            # Hardware-specific URL - ONLY search hardware model
            model_search_order = ['ticket.helpdesk.hardware']
            
        elif 'nid' in path_segments and 'tickets' in path_segments:
            # NID-specific URL - ONLY search base model
            model_search_order = ['ticket.helpdesk']
            
        else:
            # Generic /my/tickets/<id> - REDIRECT to correct specific URL
            # Check each model and redirect to proper URL to avoid ambiguity
            
            # Check Software first
            soft_ticket = request.env['ticket.helpdesk.software'].sudo().browse(ticket_id)
            if soft_ticket.exists() and soft_ticket.customer_id == partner:
                return request.redirect(f'/my/tickets/software/{ticket_id}')
            
            # Check Hardware (Moved up to prioritize over base/cloud if ID collision is ambiguous for generic URLs)
            hard_ticket = request.env['ticket.helpdesk.hardware'].sudo().browse(ticket_id)
            if hard_ticket.exists() and (hard_ticket.customer_id == partner or hard_ticket.user_id == user):
                return request.redirect(f'/my/tickets/hardware/{ticket_id}')

            # Check Cloud
            cloud_ticket = request.env['ticket.helpdesk.cloud'].sudo().browse(ticket_id)
            if cloud_ticket.exists() and cloud_ticket.customer_id == partner:
                return request.redirect(f'/my/tickets/cloud/{ticket_id}')
            
            # Check NID (base)
            nid_ticket = request.env['ticket.helpdesk'].sudo().browse(ticket_id)
            if nid_ticket.exists() and nid_ticket.customer_id == partner:
                return request.redirect(f'/my/tickets/nid/{ticket_id}')
            
            # Not found in any model
            return request.redirect('/my/tickets')
        
        # Search the determined model(s)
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

        # Render unified template for all types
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


class CloudTicketPortal(http.Controller):

    @http.route('/my/tickets/cloud/<int:ticket_id>/resolve', type='http', auth="user", website=True)
    def cloud_ticket_customer_resolve(self, ticket_id, **kw):
        ticket = request.env['ticket.helpdesk.cloud'].sudo().browse(ticket_id)
        if not ticket or ticket.customer_id != request.env.user.partner_id:
            return request.redirect('/my/tickets')

        # Find Done stage
        done_stage = request.env['ticket.stage'].sudo().search([('name', '=', 'Done')], limit=1)
        
        #To Use direct SQL to bypass ORM and avoid task field access
        if done_stage:
            request.env.cr.execute(
                "UPDATE ticket_helpdesk_cloud SET issue_fixed = 'yes', stage_id = %s WHERE id = %s",
                (done_stage.id, ticket_id)
            )
        else:
            request.env.cr.execute(
                "UPDATE ticket_helpdesk_cloud SET issue_fixed = 'yes' WHERE id = %s",
                (ticket_id,)
            )
        request.env.cr.commit()
        return request.redirect(f'/my/tickets/cloud/{ticket_id}')

    @http.route('/my/tickets/software/<int:ticket_id>/resolve', type='http', auth="user", website=True)
    def software_ticket_customer_resolve(self, ticket_id, **kw):
        ticket = request.env['ticket.helpdesk.software'].sudo().browse(ticket_id)
        if not ticket or ticket.customer_id != request.env.user.partner_id:
            return request.redirect('/my/tickets')

        # Find Done stage
        done_stage = request.env['ticket.stage'].sudo().search([('name', '=', 'Done')], limit=1)
        
        # Use direct SQL to bypass ORM and avoid task field access
        if done_stage:
            request.env.cr.execute(
                "UPDATE ticket_helpdesk_software SET issue_fixed = 'yes', stage_id = %s WHERE id = %s",
                (done_stage.id, ticket_id)
            )
        else:
            request.env.cr.execute(
                "UPDATE ticket_helpdesk_software SET issue_fixed = 'yes' WHERE id = %s",
                (ticket_id,)
            )
        request.env.cr.commit()
        return request.redirect(f'/my/tickets/software/{ticket_id}')

    @http.route('/my/tickets/hardware/<int:ticket_id>/resolve', type='http', auth="user", website=True)
    def hardware_ticket_customer_resolve(self, ticket_id, **kw):
        ticket = request.env['ticket.helpdesk.hardware'].sudo().browse(ticket_id)
        user = request.env.user
        # Hardware tickets: Allow customer OR creator to resolve
        if not ticket or (ticket.customer_id != user.partner_id and ticket.user_id != user):
            return request.redirect('/my/tickets')

        # Find Done stage
        done_stage = request.env['ticket.stage'].sudo().search([('name', '=', 'Done')], limit=1)
        
        # Use direct SQL to bypass ORM and avoid task field access
        if done_stage:
            request.env.cr.execute(
                "UPDATE ticket_helpdesk_hardware SET issue_fixed = 'yes', stage_id = %s WHERE id = %s",
                (done_stage.id, ticket_id)
            )
        else:
            request.env.cr.execute(
                "UPDATE ticket_helpdesk_hardware SET issue_fixed = 'yes' WHERE id = %s",
                (ticket_id,)
            )
        request.env.cr.commit()
        return request.redirect(f'/my/tickets/hardware/{ticket_id}')