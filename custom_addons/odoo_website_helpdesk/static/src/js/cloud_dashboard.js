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
            // pending: 0,

            show_pie: true,
            show_bar: true,
            show_line: true,

            by_issue_type: { labels: [], datasets: [] },
            by_severity: { labels: [], datasets: [] },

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
                []
            );

            this.state.total_tickets = result.total || 0;
            this.state.in_progress = result.in_progress || 0;
            this.state.resolved = result.resolved || 0;
            // this.state.pending = result.pending || 0;

            // Issue Type: used for both Pie and Bar
            this.state.by_issue_type = this.applyColors(result.by_issue_type || {}, 'pie');

            // Severity: used for Line chart
            this.state.by_severity = this.applyColors(result.by_severity || {}, 'line');

        } catch (e) {
            console.error("Cloud Dashboard load error:", e);
            this.state.error = "Failed to load dashboard data. Please refresh the page.";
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
                    borderColor: '#ced4da',
                    borderWidth: 2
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

        // Special styling for Line chart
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

    onChartTypeChange() {
        const active = [this.state.show_pie, this.state.show_bar, this.state.show_line]
            .filter(Boolean).length;
        if (active === 0) {
            this.state.show_pie = true; // Always keep at least one chart visible
        }
    }

    createNewTicket() {
        window.location.href = "/helpdesk/cloud";
    }

    viewAllTickets() {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "My Cloud Tickets",
            res_model: "ticket.helpdesk.cloud",
            domain: [["customer_id", "=", this.env.services.user.partnerId]],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            target: "current",
        });
    }

    viewInProgress() {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "In Progress Tickets",
            res_model: "ticket.helpdesk.cloud",
            domain: [["customer_id", "=", this.env.services.user.partnerId], ["stage_id.name", "=", "In Progress"]],
            target: "current",
        });
    }

    viewResolved() {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Resolved Tickets",
            res_model: "ticket.helpdesk.cloud",
            domain: [["customer_id", "=", this.env.services.user.partnerId], ["stage_id.name", "in", ["Done", "Closed"]]],
            target: "current",
        });
    }
}

actionRegistry.add("cloud.portal.dashboard", CloudPortalDashboard);