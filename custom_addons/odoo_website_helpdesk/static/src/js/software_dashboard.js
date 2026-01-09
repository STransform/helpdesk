/** @odoo-module **/

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component } from "@odoo/owl";
import { ChartRenderer } from "./chart_renderer.js";
import { Card } from "./card.js";

const actionRegistry = registry.category("actions");
const { onWillStart, useState } = owl;

export class SoftwarePortalDashboard extends Component {
    static template = "odoo_website_helpdesk.SoftwareDashboard";
    static components = { ChartRenderer, Card };

    setup() {
        this.state = useState({
            total_tickets: 0,
            in_progress: 0,
            resolved: 0,

            show_pie: true,
            show_bar: true,
            show_line: true,

            by_stage: { labels: [], datasets: [] },
            by_project_type: { labels: [], datasets: [] },
            by_severity: { labels: [], datasets: [] },

            dashboard_mode: 'manager',
            filter_project_type: 'all',

            error: null,
        });

        this.orm = useService("orm");
        this.action = useService("action");
        // Removed: this.user = useService("user"); ← This was causing the crash

        onWillStart(async () => {
            await this.loadDashboardData();
        });
    }

    async loadDashboardData() {
        try {
            const result = await this.orm.call(
                "ticket.helpdesk.software",
                "get_software_portal_dashboard_data",
                [this.state.filter_project_type]
            );

            Object.assign(this.state, {
                total_tickets: result.total || 0,
                in_progress: result.in_progress || 0,
                resolved: result.resolved || 0,
                dashboard_mode: result.dashboard_mode || 'manager',
                filter_project_type: result.current_filter || 'all',

                by_stage: this.applyColors(result.by_stage || {}, 'pie'),
                by_project_type: this.applyColors(result.by_project_type || {}, 'pie'),
                by_severity: this.applyColors(result.by_severity || {}, 'line'),
                rating_chart: this.prepareRatingChart(result.rating_distribution || {}, result.rating_average || 0),
                rating_average: result.rating_average || 0,
                rating_total: result.rating_total || 0,
            });
        } catch (e) {
            console.error("Software Dashboard error:", e);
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
        this.state.filter_project_type = ev.target.value;
        await this.loadDashboardData();
    }

    onChartTypeChange() {
        const active = [this.state.show_pie, this.state.show_bar, this.state.show_line]
            .filter(Boolean).length;
        if (active === 0) this.state.show_pie = true;
    }

    applyColors(config, chartType = 'pie') {
        if (!config || config.labels.length === 0) {
            return { labels: ["No Data"], datasets: [{ data: [1], backgroundColor: '#e9ecef' }] };
        }

        const dataset = config.datasets[0];
        const colors = ['#dc3545', '#3c4454', '#dc3545', '#4cc9f0', '#06d6a0', '#ffd60a'];

        let bg = [];
        for (let i = 0; i < config.labels.length; i++) {
            const color = colors[i % colors.length];
            bg.push(chartType === 'bar' ? color + 'cc' : color);
        }

        if (chartType === 'line') {
            dataset.backgroundColor = 'rgba(67, 97, 238, 0.15)';
            dataset.borderColor = '#dc3545';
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

        // Scrum Master: only his assigned in-house tickets
        if (mode === 'scrum_master') {
            domain.push(["scrum_master_id", "=", userId]);
            domain.push(["project_type", "=", "in_house"]);
        }
        // Developer: only his assigned in-house tickets
        else if (mode === 'developer') {
            domain.push(["developer_id", "=", userId]);
            domain.push(["project_type", "=", "in_house"]);
        }
        // Manager: optional project_type filter
        else if (mode === 'manager') {
            if (this.state.filter_project_type && this.state.filter_project_type !== 'all') {
                domain.push(["project_type", "=", this.state.filter_project_type]);
            }
        }

        return domain;
    }

    _openTicketView(title, extra = []) {
        const domain = this._getBaseDomain().concat(extra);
        this.action.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: "ticket.helpdesk.software",
            domain,
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    }

    viewAllTickets = () => this._openTicketView("All Tickets");
    viewInProgress = () => this._openTicketView("In Progress", [["stage_id.name", "=", "In Progress"]]);
    viewResolved = () => this._openTicketView("Resolved", [["stage_id.name", "in", ["Done", "Closed"]]]);
}

actionRegistry.add("software.portal.dashboard", SoftwarePortalDashboard);