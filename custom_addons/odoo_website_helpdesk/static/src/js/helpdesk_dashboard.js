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
            in_progress_issues: { value: 0 },
            officer_resolved_issues: [],
            period: 90,
            date: null,
            issue_locations_pie: { data: { labels: [], datasets: [] } },
            issue_locations_bar: { data: { labels: [], datasets: [] } },
            issue_locations_line: { data: { labels: [], datasets: [] } },
            issue_resolved_by_officer_pie: { data: { labels: [], datasets: [] } },
            issue_resolved_by_officer_bar: { data: { labels: [], datasets: [] } },
            issue_resolved_by_officer_line: { data: { labels: [], datasets: [] } },
            error: null,
        });

        this.orm = useService('orm');
        this.actionService = useService('action');
        console.log("actionService initialized:", this.actionService);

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
            const date = new Date();
            date.setDate(date.getDate() - days);
            this.state.date = date.toISOString().split('T')[0];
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
                this.state.in_progress_issues.value = result.in_progress_issues || 0;
                this.state.officer_resolved_issues = result.officer_resolved_issues || [];
                this.state.issue_locations_pie.data = result.issue_locations_pie || { labels: [], datasets: [] };
                this.state.issue_locations_bar.data = result.issue_locations_bar || { labels: [], datasets: [] };
                this.state.issue_locations_line.data = result.issue_locations_line || { labels: [], datasets: [] };
                this.state.issue_resolved_by_officer_pie.data = result.issue_resolved_by_officer_pie || { labels: [], datasets: [] };
                this.state.issue_resolved_by_officer_bar.data = result.issue_resolved_by_officer_bar || { labels: [], datasets: [] };
                this.state.issue_resolved_by_officer_line.data = result.issue_resolved_by_officer_line || { labels: [], datasets: [] };
                console.log("Issues by Location (Line) Data:", this.state.issue_locations_line.data);
                console.log("Issues Resolved by Officer (Line) Data:", this.state.issue_resolved_by_officer_line.data);
                console.log("Officer Resolved Issues:", this.state.officer_resolved_issues);
                this.state.error = null;
            } else {
                console.warn("No data returned from get_dashboard_data");
                this.state.error = "No data available";
            }
        } catch (error) {
            console.error("Error fetching dashboard data:", error);
            this.state.error = "Failed to load dashboard data";
        }
    }

    async onChangePeriod(ev) {
        this.state.period = parseInt(ev.target.value);
        this.getDates();
        await this.getDashboardData();
    }

    viewAllTickets = () => {
        if (!this.actionService) {
            console.error("actionService is not initialized");
            return;
        }
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            name: 'All Tickets',
            res_model: 'ticket.helpdesk',
            domain: [],
            view_mode: 'kanban',
            views: [[false, 'kanban'], [false, 'list'], [false, 'form']],
            target: 'current',
        });
    }

    viewResolvedTickets = () => {
        if (!this.actionService) {
            console.error("actionService is not initialized");
            return;
        }
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            name: 'Resolved Tickets',
            res_model: 'ticket.helpdesk',
            domain: [['stage_id.name', '=', 'Done']],
            view_mode: 'kanban',
            views: [[false, 'kanban'], [false, 'list'], [false, 'form']],
            target: 'current',
        });
    }

    viewInProgressTickets = () => {
        if (!this.actionService) {
            console.error("actionService is not initialized");
            return;
        }
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            name: 'In Progress Tickets',
            res_model: 'ticket.helpdesk',
            domain: [['stage_id.name', '=', 'In Progress']],
            view_mode: 'kanban',
            views: [[false, 'kanban'], [false, 'list'], [false, 'form']],
            target: 'current',
        });
    }

    viewIssuesResolvedByOfficer = (officerId) => {
        if (!this.actionService) {
            console.error("actionService is not initialized");
            return;
        }
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            name: 'Issues Resolved by Officer',
            res_model: 'ticket.helpdesk',
            domain: [['stage_id.name', '=', 'Done'], ['resolved_by', '=', officerId]],
            view_mode: 'kanban',
            views: [[false, 'kanban'], [false, 'list'], [false, 'form']],
            target: 'current',
        });
    }
}

actionRegistry.add("helpdesk.dashboard", HelpdeskDashboard);