# -*- coding: utf-8 -*-
import datetime as DT
from odoo import http
from odoo.http import request


class HelpDeskDashboard(http.Controller):
    """Controller for handling Help Desk dashboard requests."""

    # --------------------------------------------------------------------- #
    # 1. ALL-TIME DASHBOARD (no time filter)
    # --------------------------------------------------------------------- #
    @http.route(['/helpdesk_dashboard'], type='json', auth="public")
    def helpdesk_dashboard(self):
        """Return counts + IDs for Draft, In Progress, Canceled, Done, Closed."""
        # ---- stages we really need ------------------------------------------------
        stage_names = ['Draft', 'In Progress', 'Canceled', 'Done', 'Closed']
        stage_ids = {
            name: request.env['ticket.stage'].search([('name', '=', name)], limit=1).id
            for name in stage_names
        }

        # ---- helper ---------------------------------------------------------------
        def get_ticket_data(stage_id_list):
            tickets = request.env["ticket.helpdesk"].search([('stage_id', 'in', stage_id_list)])
            return len(tickets), tickets.ids

        # ---- build the dict -------------------------------------------------------
        dashboard_values = {
            # New = Draft only (Inbox removed)
            'new': get_ticket_data([stage_ids['Draft']])[0],
            'new_id': get_ticket_data([stage_ids['Draft']])[1],

            'in_progress': get_ticket_data([stage_ids['In Progress']])[0],
            'in_progress_id': get_ticket_data([stage_ids['In Progress']])[1],

            'canceled': get_ticket_data([stage_ids['Canceled']])[0],
            'canceled_id': get_ticket_data([stage_ids['Canceled']])[1],

            'done': get_ticket_data([stage_ids['Done']])[0],
            'done_id': get_ticket_data([stage_ids['Done']])[1],

            'closed': get_ticket_data([stage_ids['Closed']])[0],
            'closed_id': get_ticket_data([stage_ids['Closed']])[1],
        }
        return dashboard_values

    # --------------------------------------------------------------------- #
    # 2. LAST-WEEK DASHBOARD
    # --------------------------------------------------------------------- #
    @http.route(['/helpdesk_dashboard_week'], type='json', auth="public")
    def helpdesk_dashboard_week(self):
        """Tickets created in the last 7 days – Draft only for “new”."""
        today = DT.date.today()
        week_ago = f"{today - DT.timedelta(days=7)} "

        stage_names = ['Draft', 'In Progress', 'Canceled', 'Done', 'Closed']
        stages = {
            name: request.env['ticket.stage'].search([('name', '=', name)], limit=1).id
            for name in stage_names
        }

        def get_ticket_data(stage_id):
            count = request.env["ticket.helpdesk"].search_count([
                ('stage_id', '=', stage_id),
                ('create_date', '>', week_ago)
            ])
            ids = request.env["ticket.helpdesk"].search([
                ('stage_id', '=', stage_id),
                ('create_date', '>', week_ago)
            ]).ids
            return count, ids

        new_count, new_ids = get_ticket_data(stages['Draft'])
        in_progress_count, in_progress_ids = get_ticket_data(stages['In Progress'])
        canceled_count, canceled_ids = get_ticket_data(stages['Canceled'])
        done_count, done_ids = get_ticket_data(stages['Done'])
        closed_count, closed_ids = get_ticket_data(stages['Closed'])

        return {
            'new': new_count,
            'new_id': new_ids,
            'in_progress': in_progress_count,
            'in_progress_id': in_progress_ids,
            'canceled': canceled_count,
            'canceled_id': canceled_ids,
            'done': done_count,
            'done_id': done_ids,
            'closed': closed_count,
            'closed_id': closed_ids,
        }

    # --------------------------------------------------------------------- #
    # 3. LAST-MONTH DASHBOARD
    # --------------------------------------------------------------------- #
    @http.route(['/helpdesk_dashboard_month'], type='json', auth="public")
    def helpdesk_dashboard_month(self):
        """Tickets created in the last 30 days – Draft only for “new”."""
        today = DT.date.today()
        month_ago = today - DT.timedelta(days=30)
        week_ago = f"{month_ago} "

        stages = request.env['ticket.stage'].search([
            ('name', 'in', ['Draft', 'In Progress', 'Canceled', 'Done', 'Closed'])
        ])
        stage_ids = {s.name: s.id for s in stages}

        def get_stage_data(stage_names_list):
            ids_list = [stage_ids[n] for n in stage_names_list]
            tickets = request.env["ticket.helpdesk"].search([
                ('stage_id', 'in', ids_list),
                ('create_date', '>', week_ago)
            ])
            return len(tickets), tickets.ids

        new_count, new_ids = get_stage_data(['Draft'])
        in_progress_count, in_progress_ids = get_stage_data(['In Progress'])
        canceled_count, canceled_ids = get_stage_data(['Canceled'])
        done_count, done_ids = get_stage_data(['Done'])
        closed_count, closed_ids = get_stage_data(['Closed'])

        return {
            'new': new_count,
            'new_id': new_ids,
            'in_progress': in_progress_count,
            'in_progress_id': in_progress_ids,
            'canceled': canceled_count,
            'canceled_id': canceled_ids,
            'done': done_count,
            'done_id': done_ids,
            'closed': closed_count,
            'closed_id': closed_ids,
        }

    # --------------------------------------------------------------------- #
    # 4. LAST-YEAR DASHBOARD
    # --------------------------------------------------------------------- #
    @http.route(['/helpdesk_dashboard_year'], type='json', auth="public")
    def helpdesk_dashboard_year(self):
        """Tickets created in the last 360 days – Draft only for “new”."""
        today = DT.date.today()
        year_ago = today - DT.timedelta(days=360)

        stages = ['Draft', 'In Progress', 'Canceled', 'Done', 'Closed']
        stage_ids = {
            s: request.env['ticket.stage'].search([('name', '=', s)], limit=1).id
            for s in stages
        }

        def get_ticket_data(stage_name):
            sid = stage_ids[stage_name]
            tickets = request.env["ticket.helpdesk"].search([
                ('stage_id', '=', sid),
                ('create_date', '>', year_ago)
            ])
            return len(tickets), tickets.ids

        dashboard = {}
        for stage in stages:
            count, ids_ = get_ticket_data(stage)
            key = stage.lower()
            dashboard[key] = count
            dashboard[f'{key}_id'] = ids_
        return dashboard