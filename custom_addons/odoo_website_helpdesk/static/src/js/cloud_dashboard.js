/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component } from "@odoo/owl";
import { ChartRenderer } from "./chart_renderer.js";
import { Card } from "./card.js";

const actionRegistry = registry.category("actions");
const { onWillStart, useState } = owl;

export class CloudPortalDashboard extends Component {
    static template = "odoo_website_helpdesk.CloudDashboard";
    static components = { ChartRenderer, Card };

    setup() {
        this.state = useState({
            total_tickets: 0,
            in_progress: 0,
            resolved: 0,

            show_pie: true,
            show_bar: true,
            show_line: true,

            by_issue_type: { labels: [], datasets: [] },
            by_severity: { labels: [], datasets: [] },

            dashboard_mode: 'portal',
            filter_issue_type: 'all',

            error: null,
        });

        this.orm = useService("orm");
        this.actionService = useService("action");

        onWillStart(async () => {
            await this.loadDashboardData();
        });
    }

    async loadDashboardData() {
        try {
            const result = await this.orm.call(
                "ticket.helpdesk.cloud",
                "get_cloud_portal_dashboard_data",
                [this.state.filter_issue_type]
            );

            this.state.total_tickets = result.total || 0;
            this.state.in_progress = result.in_progress || 0;
            this.state.resolved = result.resolved || 0;

            this.state.dashboard_mode = result.dashboard_mode || 'portal';
            this.state.filter_issue_type = result.current_filter || 'all';

            this.state.by_issue_type = this.applyColors(result.by_issue_type || {}, 'pie');
            this.state.by_severity = this.applyColors(result.by_severity || {}, 'line');

        } catch (e) {
            console.error("Cloud Dashboard load error:", e);
            this.state.error = "Failed to load dashboard data. Please refresh the page.";
        }
    }

    async onFilterChange(ev) {
        this.state.filter_issue_type = ev.target.value;
        await this.loadDashboardData();
    }

    onChartTypeChange = () => {
        const active = [this.state.show_pie, this.state.show_bar, this.state.show_line]
            .filter(Boolean).length;
        if (active === 0) {
            this.state.show_pie = true;
        }
    }

    applyColors(config, chartType = 'pie') {
        if (!config || !Array.isArray(config.labels) || config.labels.length === 0) {
            return {
                labels: ["No Data Available"],
                datasets: [{
                    data: [1],
                    label: "Tickets",
                    backgroundColor: '#e9ecef',
                }]
            };
        }

        const dataset = config.datasets[0] || { data: [], label: 'Tickets' };
        const count = config.labels.length;
        const baseColors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899'];

        let backgroundColor = [];
        let borderColor = [];

        for (let i = 0; i < count; i++) {
            const color = baseColors[i % baseColors.length];
            backgroundColor.push(chartType === 'bar' ? color + 'cc' : color);
            borderColor.push(color);
        }

        if (chartType === 'line') {
            backgroundColor = 'rgba(59, 130, 246, 0.15)';
            borderColor = '#3b82f6';
            dataset.fill = true;
            dataset.tension = 0.4;
            dataset.pointRadius = 6;
            dataset.pointHoverRadius = 9;
            dataset.pointBackgroundColor = '#3b82f6';
            dataset.pointBorderColor = '#ffffff';
            dataset.pointBorderWidth = 3;
            dataset.borderWidth = 4;
        } else {
            dataset.borderWidth = 2;
        }

        dataset.backgroundColor = backgroundColor;
        dataset.borderColor = borderColor;

        return {
            labels: config.labels,
            datasets: [dataset]
        };
    }

    // CRITICAL FIX: Get correct base domain based on ROLE
    _getBaseDomain = () => {
        let domain = [];

        // Portal user: only their tickets
        if (this.state.dashboard_mode === 'portal') {
            domain.push(["customer_id", "=", this.env.services.user.partnerId]);
        }

        // Engineer: only technical
        else if (this.state.dashboard_mode === 'engineer') {
            domain.push(["issue_type", "=", "technical"]);
        }

        // Finance: only financial
        else if (this.state.dashboard_mode === 'finance') {
            domain.push(["issue_type", "=", "financial"]);
        }

        // Manager: only apply filter if not 'all'
        else if (this.state.dashboard_mode === 'manager') {
            if (this.state.filter_issue_type !== 'all') {
                domain.push(["issue_type", "=", this.state.filter_issue_type]);
            }
            // If 'all', show everything → no domain
        }

        return domain;
    }

    _openTicketView = (title, extraDomain = []) => {
        let domain = this._getBaseDomain();
        if (extraDomain.length > 0) {
            domain = domain.concat(extraDomain);
        }

        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: "ticket.helpdesk.cloud",
            domain: domain,
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    }

    // Card clicks - now respect role-based filtering
    viewAllTickets = () => {
        this._openTicketView("My Tickets");
    }

    viewInProgress = () => {
        this._openTicketView("In Progress Tickets", [["stage_id.name", "=", "In Progress"]]);
    }

    viewResolved = () => {
        this._openTicketView("Resolved Tickets", [["stage_id.name", "in", ["Done", "Closed"]]]);
    }

    createNewTicket = () => {
        window.location.href = "/helpdesk/cloud";
    }
}

actionRegistry.add("cloud.portal.dashboard", CloudPortalDashboard);