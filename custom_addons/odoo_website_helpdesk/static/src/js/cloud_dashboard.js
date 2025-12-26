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
            pending: 0,

            show_pie: true,
            show_bar: true,
            show_line: true,

            by_issue_type: { labels: [], datasets: [] },
            by_service_type: { labels: [], datasets: [] },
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
            this.state.pending = result.pending || 0;

            // Apply professional colors per chart type
            this.state.by_issue_type = this.applyColors(result.by_issue_type, 'pie');
            this.state.by_service_type = this.applyColors(result.by_service_type, 'bar');
            this.state.by_severity = this.applyColors(result.by_severity, 'line');

        } catch (e) {
            console.error("Cloud Dashboard load error:", e);
            this.state.error = "Failed to load your dashboard data.";
        }
    }

    applyColors(config, chartType = 'pie') {
        if (!config || !Array.isArray(config.labels) || config.labels.length === 0) {
            return {
                labels: ["No data"],
                datasets: [{
                    data: [1],
                    label: "Tickets",
                    backgroundColor: ['#adb5bd'],
                    borderColor: ['#6c757d'],
                    borderWidth: 2
                }]
            };
        }

        const dataset = config.datasets[0] || { data: [], label: 'Tickets' };
        const labelsCount = config.labels.length;

        let backgroundColor = [];
        let borderColor = [];

        if (chartType === 'pie') {
            // Professional blue-purple palette
            const colors = [
                '#3b82f6', // blue-500
                '#6366f1', // indigo-500
                '#8b5cf6', // violet-500
                '#a855f7', // purple-500
                '#d946ef', // fuchsia-500
                '#ec4899', // pink-500
                '#f43f5e', // rose-500
            ];
            backgroundColor = colors.slice(0, labelsCount);
            borderColor = backgroundColor.map(c => c + 'dd'); // Slight transparency on hover
        }
        else if (chartType === 'bar') {
            // Clean green-teal corporate palette
            const colors = [
                '#10b981', // emerald-500
                '#14b8a6', // teal-500
                '#06b6d4', // cyan-500
                '#0ea5e9', // sky-500
                '#3b82f6', // blue-500
                '#6366f1', // indigo-500
            ];
            backgroundColor = colors.slice(0, labelsCount).map(c => c + 'cc'); // 80% opacity
            borderColor = colors.slice(0, labelsCount);
        }
        else if (chartType === 'line') {
            // Elegant blue line with area fill
            backgroundColor = 'rgba(59, 130, 246, 0.1)'; // blue-500 with 10% opacity
            borderColor = '#3b82f6'; // solid blue-500
            dataset.fill = true;
            dataset.tension = 0.4;
            dataset.pointBackgroundColor = '#3b82f6';
            dataset.pointBorderColor = '#ffffff';
            dataset.pointBorderWidth = 3;
            dataset.pointRadius = 6;
            dataset.pointHoverRadius = 8;
            dataset.pointHoverBackgroundColor = '#3b82f6';
            dataset.pointHoverBorderColor = '#ffffff';
        }

        dataset.backgroundColor = backgroundColor;
        dataset.borderColor = borderColor;
        dataset.borderWidth = chartType === 'line' ? 3 : 2;

        return {
            labels: config.labels,
            datasets: [dataset]
        };
    }

    onChartTypeChange() {
        const checked = [this.state.show_pie, this.state.show_bar, this.state.show_line]
            .filter(Boolean).length;
        if (checked === 0) this.state.show_pie = true;
    }

    // Quick Actions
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
            view_mode: "kanban,list,form",
            target: "current",
        });
    }

    viewInProgress() {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "In Progress Tickets",
            res_model: "ticket.helpdesk.cloud",
            domain: [
                ["customer_id", "=", this.env.services.user.partnerId],
                ["stage_id.name", "=", "In Progress"]
            ],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            target: "current",
        });
    }

    viewResolved() {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Resolved Tickets",
            res_model: "ticket.helpdesk.cloud",
            domain: [
                ["customer_id", "=", this.env.services.user.partnerId],
                ["stage_id.name", "in", ["Done", "Closed"]]
            ],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            target: "current",
        });
    }
}

actionRegistry.add("cloud.portal.dashboard", CloudPortalDashboard);