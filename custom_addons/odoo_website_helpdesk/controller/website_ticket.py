from odoo.addons.portal.controllers.portal import CustomerPortal
from odoo.http import request
from odoo import http


class CloudAwareCustomerPortal(CustomerPortal):

    @http.route(['/my', '/my/home'], type='http', auth="user", website=True)
    def home(self, **kw):
        """
        Override the default portal home page.
        Redirect cloud, software, and hardware support users directly to their dashboard.
        """
        user = request.env.user
        partner = user.partner_id

        if partner and partner.support_type in ['cloud', 'software', 'hardware']:
            if user.has_group('base.group_user'):
                return request.redirect('/web')

        # For non-cloud/software/hardware users, show normal portal home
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

    def _count_all_tickets(self, partner):
        """
        Efficiently count tickets using search_count instead of fetching records.
        """
        Tickets = request.env['ticket.helpdesk'].sudo()
        Cloud = request.env['ticket.helpdesk.cloud'].sudo()
        Software = request.env['ticket.helpdesk.software'].sudo()
        Hardware = request.env['ticket.helpdesk.hardware'].sudo()

        c1 = Tickets.search_count([('customer_id', '=', partner.id)])
        c2 = Cloud.search_count([('customer_id', '=', partner.id)])
        c3 = Software.search_count([('customer_id', '=', partner.id)])
        
        if request.env.user.partner_id.id == partner.id:
            c4 = Hardware.search_count(['|', ('customer_id', '=', partner.id), ('user_id', '=', request.env.user.id)])
        else:
            c4 = Hardware.search_count([('customer_id', '=', partner.id)])

        return c1 + c2 + c3 + c4

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'ticket_count' in counters:
            partner = request.env.user.partner_id
            values['ticket_count'] = self._count_all_tickets(partner)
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
        return request.render("odoo_website_helpdesk.portal_my_tickets_new", values)

    # Helper for rendering
    def _render_ticket_page(self, ticket):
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

    # 1. NID Ticket Detail
    @http.route('/my/tickets/nid/<int:ticket_id>', type='http', auth="user", website=True)
    def portal_ticket_detail_nid(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        ticket = request.env['ticket.helpdesk'].sudo().browse(ticket_id)
        if ticket.exists() and ticket.customer_id == partner:
            return self._render_ticket_page(ticket)
        return request.redirect('/my/tickets')

    # 2. Cloud Ticket Detail
    @http.route('/my/tickets/cloud/<int:ticket_id>', type='http', auth="user", website=True)
    def portal_ticket_detail_cloud(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        ticket = request.env['ticket.helpdesk.cloud'].sudo().browse(ticket_id)
        if ticket.exists() and ticket.customer_id == partner:
             return self._render_ticket_page(ticket)
        return request.redirect('/my/tickets')

    # 3. Software Ticket Detail
    @http.route('/my/tickets/software/<int:ticket_id>', type='http', auth="user", website=True)
    def portal_ticket_detail_software(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        ticket = request.env['ticket.helpdesk.software'].sudo().browse(ticket_id)
        if ticket.exists() and ticket.customer_id == partner:
             return self._render_ticket_page(ticket)
        return request.redirect('/my/tickets')

    # 4. Hardware Ticket Detail
    @http.route('/my/tickets/hardware/<int:ticket_id>', type='http', auth="user", website=True)
    def portal_ticket_detail_hardware(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        user = request.env.user
        ticket = request.env['ticket.helpdesk.hardware'].sudo().browse(ticket_id)
        # Hardware tickets: Allow access if user is customer OR creator
        if ticket.exists() and (ticket.customer_id == partner or ticket.user_id == user):
             return self._render_ticket_page(ticket)
        return request.redirect('/my/tickets')

    # 5. Generic / Legacy Fallback
    @http.route('/my/tickets/<int:ticket_id>', type='http', auth="user", website=True)
    def portal_ticket_detail_generic(self, ticket_id, **kw):
        partner = request.env.user.partner_id
        user = request.env.user
        
        # Check Cloud (Prioritize to avoid ID collision falling through to wrong type)
        c = request.env['ticket.helpdesk.cloud'].sudo().browse(ticket_id)
        if c.exists() and c.customer_id == partner:
             return request.redirect(f'/my/tickets/cloud/{ticket_id}')

        # Check Software
        s = request.env['ticket.helpdesk.software'].sudo().browse(ticket_id)
        if s.exists() and s.customer_id == partner:
             return request.redirect(f'/my/tickets/software/{ticket_id}')
             
        # Check Hardware
        h = request.env['ticket.helpdesk.hardware'].sudo().browse(ticket_id)
        if h.exists() and (h.customer_id == partner or h.user_id == user):
             return request.redirect(f'/my/tickets/hardware/{ticket_id}')
             
        # Check NID (base)
        n = request.env['ticket.helpdesk'].sudo().browse(ticket_id)
        if n.exists() and n.customer_id == partner:
             return request.redirect(f'/my/tickets/nid/{ticket_id}')
             
        return request.redirect('/my/tickets')
    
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