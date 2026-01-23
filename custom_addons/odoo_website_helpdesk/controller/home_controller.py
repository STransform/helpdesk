# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request


class HelpdeskHomeController(http.Controller):
    """Controller for the main helpdesk home page."""

    @http.route(['/'], type='http', auth="public", website=True, sitemap=True)
    def helpdesk_home(self, **kw):
        """
        Render the main helpdesk home page showcasing all support types.
        Accessible at the root URL (/).
        """
        # Fetch Rating Statistics and Testimonials
        rating_stats, testimonials = self._get_rating_data()

        values = {
            'page_name': 'home',
            'rating_stats': rating_stats,
            'testimonials': testimonials,
        }
        return request.render('odoo_website_helpdesk.home_page', values)

    def _get_rating_data(self):
        """
        Aggregates rating data from all ticket models.
        Returns:
            rating_stats: dict with average, total count, distribution
            testimonials: list of top rated tickets with comments
        """
        TicketModels = [
            'ticket.helpdesk',
            'ticket.helpdesk.cloud',
            'ticket.helpdesk.software',
            'ticket.helpdesk.hardware'
        ]
        
        all_ratings = []
        testimonials = []

        for model_name in TicketModels:
            Model = request.env[model_name].sudo()
            # Search for rated tickets
            # Filter: rating is set and not '0' (Not Rated)
            domain = [('rating', '!=', '0'), ('rating', '!=', False)]
            rated_tickets = Model.search(domain)

            for ticket in rated_tickets:
                try:
                    rating_val = int(ticket.rating)
                    all_ratings.append(rating_val)

                    # Collect Testimonials: 4 or 5 stars with a comment
                    if rating_val >= 4 and ticket.rating_comment:
                        customer_name = ticket.customer_name or ticket.customer_id.name or "Valued Customer"
                        role = ticket.customer_id.function if ticket.customer_id and ticket.customer_id.function else "Customer"
                        
                        # To Use avatar from partner if available
                        avatar_url = '/web/image/res.partner/%s/avatar_128' % ticket.customer_id.id if ticket.customer_id else None

                        testimonials.append({
                            'id': ticket.id,
                            'rating': rating_val,
                            'comment': ticket.rating_comment,
                            'customer_name': customer_name,
                            'role': role,
                            'avatar_url': avatar_url,
                            'model': model_name
                        })
                except (ValueError, TypeError):
                    continue

        # Calculate Statistics
        total_rated = len(all_ratings)
        average = sum(all_ratings) / total_rated if total_rated > 0 else 0.0

        # Sort testimonials by rating (desc) then specific selection criteria (e.g. length of comment)
        # Limit to 4 recent ones for display
        testimonials.sort(key=lambda x: x['rating'], reverse=True)
        testimonials = testimonials[:4] 

        rating_stats = {
            'average': round(average, 1),
            'total_rated': total_rated,
            # 'distribution': distribution, # Add if needed later
        }

        return rating_stats, testimonials
