/** @odoo-module **/

import { registry } from "@web/core/registry";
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
            total: 0,
            in_progress: 0,
            resolved: 0,
            pending: 0,

            show_pie: true,
            show_bar: true,
            show_line: true,

            by_stage: { labels: [], datasets: [] },
            by_issue_type: { labels: [], datasets: [] },
            by_severity: { labels: [], datasets: [] },

            dashboard_mode: 'manager',
            current_filter: 'all',

            error: null,
        });

        this.orm = this.env.services.orm;
        this.action = this.env.services.action;

        onWillStart(async () => {
            await this.loadDashboardData();
        });
    }

    async loadDashboardData() {
        try {
            const result = await this.orm.call(
                "ticket.helpdesk.cloud",
                "get_cloud_portal_dashboard_data",
                [this.state.current_filter]
            );

            Object.assign(this.state, {
                total: result.total || 0,
                in_progress: result.in_progress || 0,
                resolved: result.resolved || 0,
                pending: result.pending || 0,
                dashboard_mode: result.dashboard_mode || 'manager',
                current_filter: result.current_filter || 'all',
                dashboard_domain: result.dashboard_domain || [],  // ← ADD THIS

                by_stage: this.applyColors(result.by_stage || {}, 'pie'),
                by_issue_type: this.applyColors(result.by_issue_type || {}, 'pie'),
                by_severity: this.applyColors(result.by_severity || {}, 'line'),
                rating_chart: this.prepareRatingChart(result.rating_distribution || {}, result.rating_average || 0),
                rating_average: result.rating_average || 0,
                rating_total: result.rating_total || 0,
            });
        } catch (e) {
            console.error("Cloud Dashboard error:", e);
            this.state.error = "Failed to load dashboard data.";
        }
    }
    prepareRatingChart(distribution, average) {
        const labels = ["5 Stars", "4 Stars", "3 Stars", "2 Stars", "1 Star"];
        const data = [
            distribution['5'] || 0,
            distribution['4'] || 0,
            distribution['3'] || 0,
            distribution['2'] || 0,
            distribution['1'] || 0
        ];

        if (data.reduce((a, b) => a + b, 0) === 0) {
            return {
                labels: ["No Ratings"],
                datasets: [{ data: [1], backgroundColor: ['#e9ecef'] }]
            };
        }

        const colors = ['#06d6a0', '#4cc9f0', '#ffd60a', '#ff9f1c', '#ff6b6b'];

        return {
            labels: labels,
            datasets: [{
                data: data,
                backgroundColor: colors,
                borderColor: colors,
                borderWidth: 2,
                hoverOffset: 8
            }]
        };
    }

    async onFilterChange(ev) {
        this.state.current_filter = ev.target.value;
        await this.loadDashboardData();
    }

    onChartTypeChange() {
        const active = [this.state.show_pie, this.state.show_bar, this.state.show_line]
            .filter(Boolean).length;
        if (active === 0) this.state.show_pie = true;
    }

    applyColors(config, chartType = 'pie') {
        if (!config || !config.labels || config.labels.length === 0) {
            return { labels: ["No Data"], datasets: [{ data: [1], backgroundColor: '#e9ecef' }] };
        }

        const dataset = config.datasets[0];
        const colors = ['#e83c12ff', '#0f0e19ff', '#7209b7', '#4cc9f0', '#06d6a0', '#ffd60a', '#ff6b6b'];

        let bg = [];
        for (let i = 0; i < config.labels.length; i++) {
            const color = colors[i % colors.length];
            bg.push(chartType === 'bar' ? color + 'cc' : color);
        }

        if (chartType === 'line') {
            dataset.backgroundColor = 'rgba(67, 97, 238, 0.15)';
            dataset.borderColor = '#4361ee';
            dataset.fill = true;
            dataset.tension = 0.4;
            dataset.pointRadius = 6;
            dataset.pointHoverRadius = 9;
            dataset.pointBackgroundColor = '#4361ee';
            dataset.pointBorderColor = '#fff';
            dataset.pointBorderWidth = 3;
            dataset.borderWidth = 4;
        } else {
            dataset.backgroundColor = bg;
            dataset.borderColor = bg.map(c => c.replace('cc', ''));
            dataset.borderWidth = 2;
        }

        return { labels: config.labels, datasets: [dataset] };
    }

    _getBaseDomain() {
        const mode = this.state.dashboard_mode;
        const userId = this.env.userId;

        if (!userId) {
            console.warn("User ID not available in env");
            return [];
        }

        const domain = [];

        if (mode === 'engineer') {
            domain.push(['issue_type', '=', 'technical']);
        } else if (mode === 'finance') {
            domain.push(['issue_type', '=', 'financial']);
        } else if (mode === 'manager') {
            if (this.state.current_filter && this.state.current_filter !== 'all') {
                domain.push(['issue_type', '=', this.state.current_filter]);
            }
        }

        return domain;
    }

    _openTicketView(title, stage_domain = []) {
        // Use the exact same domain used for dashboard counts
        let domain = [...(this.state.dashboard_domain || [])];

        // Add stage filter if needed
        if (stage_domain.length > 0) {
            domain = domain.concat(stage_domain);
        }

        this.action.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: "ticket.helpdesk.cloud",
            domain: domain,
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    }

    viewAllTickets = () => this._openTicketView("All Cloud Tickets");
    viewPending = () => this._openTicketView("Pending Tickets", [["stage_id.name", "in", ["Inbox", "Draft"]]]);
    viewInProgress = () => this._openTicketView("In Progress Tickets", [["stage_id.name", "=", "In Progress"]]);
    viewResolved = () => this._openTicketView("Resolved Tickets", [["stage_id.name", "in", ["Done", "Closed"]]])
}

actionRegistry.add("cloud.portal.dashboard", CloudPortalDashboard);