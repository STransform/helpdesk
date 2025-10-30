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
        this.state = useState({
            total_issues: { value: 0 },
            resolved_issues: { value: 0 },
            in_progress_issues: { value: 0 },
            officer_resolved_issues: [],
            period: 90,
            date: null,

            // Chart visibility
            show_pie: true,
            show_bar: false,
            show_line: false,

            // Chart data
            issue_locations_pie: { labels: [], datasets: [] },
            issue_locations_bar: { labels: [], datasets: [] },
            issue_locations_line: { labels: [], datasets: [] },
            issue_resolved_by_officer_pie: { labels: [], datasets: [] },
            issue_resolved_by_officer_bar: { labels: [], datasets: [] },
            issue_resolved_by_officer_line: { labels: [], datasets: [] },

            error: null,

            // Report – start EMPTY
            report_period: "none",   // <-- NEW: no data by default
            date_from: null,
            date_to: null,
            report_tickets: [],
        });

        this.orm = useService("orm");
        this.actionService = useService("action");

        onWillStart(async () => {
            await this.getDates();
            await this.getDashboardData();
            // NOTE: loadReportData() is NOT called here → table stays empty
        });
    }

    // -------------------------------------------------
    // Helpers
    // -------------------------------------------------
    async getDates() {
        const days = parseInt(this.state.period, 10);
        if (days === 0) {
            this.state.date = null;
        } else {
            const d = new Date();
            d.setDate(d.getDate() - days);
            this.state.date = d.toISOString().split("T")[0];
        }
    }

    async getDashboardData() {
        try {
            const result = await this.orm.call("ticket.helpdesk", "get_dashboard_data", [this.state.date]);
            if (!result) return;

            const safeChart = (data) => {
                if (!data || !Array.isArray(data.labels)) {
                    return { labels: [], datasets: [] };
                }
                if (!Array.isArray(data.datasets)) {
                    return { labels: data.labels, datasets: [] };
                }
                return data;
            };

            this.state.issue_locations_pie = safeChart(result.issue_locations_pie);
            this.state.issue_locations_bar = safeChart(result.issue_locations_bar);
            this.state.issue_locations_line = safeChart(result.issue_locations_line);
            this.state.issue_resolved_by_officer_pie = safeChart(result.issue_resolved_by_officer_pie);
            this.state.issue_resolved_by_officer_bar = safeChart(result.issue_resolved_by_officer_bar);
            this.state.issue_resolved_by_officer_line = safeChart(result.issue_resolved_by_officer_line);

            this.state.total_issues.value = result.total_issues || 0;
            this.state.resolved_issues.value = result.resolved_issues || 0;
            this.state.in_progress_issues.value = result.in_progress_issues || 0;
            this.state.officer_resolved_issues = result.officer_resolved_issues || [];
        } catch (e) {
            console.error("Dashboard data error:", e);
            this.state.error = "Failed to load dashboard data";
        }
    }

    async onChangePeriod(ev) {
        this.state.period = ev.target.value;
        await this.getDates();
        await this.getDashboardData();
        // Keep report empty unless user picks a report period
    }

    onChartTypeChange() {
        const checked = [this.state.show_pie, this.state.show_bar, this.state.show_line].filter(Boolean).length;
        if (checked === 0) this.state.show_pie = true;
    }

    // -------------------------------------------------
    // Report Data – only runs when a real period is selected
    // -------------------------------------------------
    async loadReportData() {
        // 1. If "none" → clear table and exit
        if (this.state.report_period === "none") {
            this.state.report_tickets = [];
            return;
        }

        let domain = [];

        if (this.state.report_period === "custom") {
            if (!this.state.date_from || !this.state.date_to) return;
            domain = [
                ["create_date", ">=", this.state.date_from],
                ["create_date", "<=", this.state.date_to + " 23:59:59"],
            ];
        } else {
            const days = parseInt(this.state.report_period, 10);
            const d = new Date();
            d.setDate(d.getDate() - days);
            domain = [["create_date", ">=", d.toISOString().split("T")[0]]];
        }

        try {
            const tickets = await this.orm.searchRead(
                "ticket.helpdesk",
                domain,
                ["name", "subject", "location_id", "stage_id", "create_date", "resolved_by", "end_date"],
                { limit: 500 }
            );
            this.state.report_tickets = tickets.map((t) => ({
                ...t,
                location_id: t.location_id ? { name: t.location_id[1] } : null,
                stage_id: { name: t.stage_id[1] },
                resolved_by: t.resolved_by ? { name: t.resolved_by[1] } : null,
            }));
        } catch (e) {
            console.error("Report data error:", e);
            this.state.report_tickets = [];
        }
    }

    exportToExcel() {
        const data = this.state.report_tickets.map((t) => ({
            "Ticket #": t.name,
            Subject: t.subject,
            Location: t.location_id?.name || "",
            Stage: t.stage_id.name,
            "Raised On": t.create_date.split(" ")[0],
            "Resolved By": t.resolved_by?.name || "",
            "Due On": t.end_date?.split(" ")[0] || "",
        }));

        const ws = XLSX.utils.json_to_sheet(data);
        const wb = XLSX.utils.book_new();
        XLSX.utils.book_append_sheet(wb, ws, "Tickets");
        XLSX.writeFile(wb, `Helpdesk_Report_${new Date().toISOString().split("T")[0]}.xlsx`);
    }

  async openReportWizard() {
    if (this.state.report_period === "none") return;

    let date_from, date_to;
    const today = new Date().toISOString().split("T")[0];

    if (this.state.report_period === "custom") {
        if (!this.state.date_from || !this.state.date_to) {
            this.env.services.notification.add("Please select both dates.", { type: "warning" });
            return;
        }
        date_from = this.state.date_from;
        date_to = this.state.date_to;
    } else {
        const days = parseInt(this.state.report_period, 10);
        const d = new Date();
        d.setDate(d.getDate() - days);
        date_from = d.toISOString().split("T")[0];
        date_to = today;
    }

    try {
        const action = await this.orm.call(
            "ticket.helpdesk",
            "action_print_dashboard_report",
            [this.state.report_period, date_from, date_to]  // ← args: [period, from, to]
        );
        if (action) this.actionService.doAction(action);
    } catch (err) {
        // SHOW REAL ERROR FROM SERVER
        const msg = err.message?.data?.message || err.message || "Unknown error";
        console.error("PDF ERROR:", err);
        this.env.services.notification.add(`PDF Failed: ${msg}`, { type: "danger" });
    }
}
    // -------------------------------------------------
    // Card click actions 
    // -------------------------------------------------
    viewAllTickets = () =>
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "All Tickets",
            res_model: "ticket.helpdesk",
            domain: [],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });

    viewResolvedTickets = () =>
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Resolved Tickets",
            res_model: "ticket.helpdesk",
            domain: [["stage_id.name", "in", ["Done", "Closed"]]],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });

    viewInProgressTickets = () =>
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "In Progress Tickets",
            res_model: "ticket.helpdesk",
            domain: [["stage_id.name", "=", "In Progress"]],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });

    viewIssuesResolvedByOfficer = (officerId) =>
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Issues Resolved by Officer",
            res_model: "ticket.helpdesk",
            domain: [
                ["stage_id.name", "in", ["Done", "Closed"]],
                ["resolved_by", "=", officerId],
            ],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
}

// Register the client action
actionRegistry.add("helpdesk.dashboard", HelpdeskDashboard);