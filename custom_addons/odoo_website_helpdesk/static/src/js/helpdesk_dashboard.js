/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component } from "@odoo/owl";
import { ChartRenderer } from "./chart_renderer.js";
import { Card } from "./card.js";

const actionRegistry = registry.category("actions");
const { onWillStart, useState } = owl;

export class HelpdeskDashboard extends Component {
    static template = "helpdesk.Dashboard";
    static components = { ChartRenderer, Card };

    setup() {
        console.log("HelpdeskDashboard: Component setup started");
        this.state = useState({
            total_issues: { value: 0 },
            resolved_issues: { value: 0 },
            in_progress_issues: { value: 0 }, // New state for in-progress issues
            average_resolution_time: { value: 0 },
            period: 90,
            date: moment().subtract(90, 'days').format('YYYY-MM-DD'),
            issue_locations: { data: { labels: [], datasets: [] } },
            officer_performance: { data: { labels: [], datasets: [] } },
        });

        this.orm = useService('orm');
        this.actionService = useService('action');

        onWillStart(async () => {
            console.log("HelpdeskDashboard: Initializing data...");
            this.getDates();
            await this.getDashboardData();
        });
    }

    getDates() {
        const days = parseInt(this.state.period);
        if (days === 0) {
            this.state.date = null; // All time
        } else {
            this.state.date = moment().subtract(days, 'days').format('YYYY-MM-DD');
        }
        console.log("Computed date range:", this.state.date);
    }

    async getDashboardData() {
        console.log("Fetching dashboard data for period:", this.state.period, "date:", this.state.date);
        try {
            const result = await this.orm.call(
                "ticket.helpdesk",
                "get_dashboard_data",
                [this.state.date]
            );
            console.log("Dashboard data received:", result);
            if (result) {
                this.state.total_issues.value = result.total_issues || 0;
                this.state.resolved_issues.value = result.resolved_issues || 0;
                this.state.in_progress_issues.value = result.in_progress_issues || 0; // Update state
                this.state.average_resolution_time.value = result.average_resolution_time || 0;
                this.state.issue_locations.data = result.issue_locations || { labels: [], datasets: [] };
                this.state.officer_performance.data = result.officer_performance || { labels: [], datasets: [] };
            } else {
                console.warn("No data returned from get_dashboard_data");
            }
        } catch (error) {
            console.error("Error fetching dashboard data:", error);
        }
    }

    async onChangePeriod(ev) {
        this.state.period = parseInt(ev.target.value);
        this.getDates();
        await this.getDashboardData();
    }

    viewAllTickets() {
        this.actionService.doAction('odoo_website_helpdesk.helpdesk_ticket_action_all');
    }

    viewResolvedTickets() {
        this.actionService.doAction('odoo_website_helpdesk.helpdesk_ticket_action_resolved');
    }

    viewInProgressTickets() { // New method to view in-progress tickets
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            name: 'In Progress Tickets',
            res_model: 'ticket.helpdesk',
            domain: [['stage_id.name', '=', 'In Progress']],
            view_mode: 'kanban,list,form,calendar,activity,pivot,graph',
        });
    }
}

console.log("HelpdeskDashboard: Registering helpdesk.dashboard action");
actionRegistry.add("helpdesk.dashboard", HelpdeskDashboard);
console.log("HelpdeskDashboard: Action registered successfully");