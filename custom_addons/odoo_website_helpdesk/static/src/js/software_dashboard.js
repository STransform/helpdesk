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

            by_project_type: { labels: [], datasets: [] },
            by_stage: { labels: [], datasets: [] },

            dashboard_mode: 'portal',
            filter_project_type: 'all',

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
                "ticket.helpdesk.software",
                "get_software_portal_dashboard_data",
                [this.state.filter_project_type]
            );

            this.state.total_tickets = result.total || 0;
            this.state.in_progress = result.in_progress || 0;
            this.state.resolved = result.resolved || 0;

            this.state.dashboard_mode = result.dashboard_mode || 'portal';
            this.state.filter_project_type = result.current_filter || 'all';

            this.state.by_project_type = this.applyColors(result.by_project_type || {}, 'pie');
            this.state.by_stage = this.applyColors(result.by_stage || {}, 'bar');

        } catch (e) {
            console.error("Software Dashboard load error:", e);
            this.state.error = "Failed to load dashboard data. Please refresh the page.";
        }
    }

    async onFilterChange(ev) {
        this.state.filter_project_type = ev.target.value;
        await this.loadDashboardData();
    }

    onChartTypeChange = () => {
        // Simple toggle logic if needed, currently both shown by default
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
        const baseColors = ['#6610f2', '#fd7e14', '#20c997', '#e83e8c', '#0d6efd', '#ffc107'];

        let backgroundColor = [];
        let borderColor = [];

        for (let i = 0; i < count; i++) {
            const color = baseColors[i % baseColors.length];
            backgroundColor.push(chartType === 'bar' ? color + 'cc' : color);
            borderColor.push(color);
        }

        dataset.backgroundColor = backgroundColor;
        dataset.borderColor = borderColor;
        dataset.borderWidth = 1;

        return {
            labels: config.labels,
            datasets: [dataset]
        };
    }

    _getBaseDomain = () => {
        let domain = [];

        if (this.state.dashboard_mode === 'portal') {
            domain.push(["customer_id", "=", this.env.services.user.partnerId]);
        }
        else if (this.state.dashboard_mode === 'developer') {
            domain.push(["developer_id", "=", this.env.services.user.userId]); // Using userId from session context usually
        }
        else if (this.state.dashboard_mode === 'scrum_master') {
            domain.push(["scrum_master_id", "=", this.env.services.user.userId]);
        }
        else if (this.state.dashboard_mode === 'manager') {
            if (this.state.filter_project_type !== 'all') {
                domain.push(["project_type", "=", this.state.filter_project_type]);
            }
        }
        return domain;
    }

    _openTicketView = (title, extraDomain = []) => {
        // We rely on backend action for base domain usually, or construct it here
        // Ideally we should use the same action ID but modify domain in context

        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: title,
            res_model: "ticket.helpdesk.software",
            domain: this._getBaseDomain().concat(extraDomain),
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    }

    viewAllTickets = () => {
        this._openTicketView("All Software Tickets");
    }

    viewInProgress = () => {
        this._openTicketView("In Progress Tickets", [["stage_id.name", "=", "In Progress"]]);
    }

    viewResolved = () => {
        this._openTicketView("Resolved Tickets", [["stage_id.name", "in", ["Done", "Closed"]]]);
    }

    createNewTicket = () => {
        window.location.href = "/helpdesk/software";
    }
}

actionRegistry.add("software.portal.dashboard", SoftwarePortalDashboard);
