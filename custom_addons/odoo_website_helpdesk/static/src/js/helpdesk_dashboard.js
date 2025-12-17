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
            // Common / Default
            total_issues: { value: 0 },
            resolved_issues: { value: 0 },
            in_progress_issues: { value: 0 },
            officer_resolved_issues: [],
            period: 90,
            date: null,
            uid: null,

            // Chart type toggles
            show_pie: true,
            show_bar: true,
            show_line: true,
            show_officer_section: true,

            // Default Charts
            issue_locations_pie: { labels: [], datasets: [] },
            issue_locations_bar: { labels: [], datasets: [] },
            issue_locations_line: { labels: [], datasets: [] },
            issue_resolved_by_officer_pie: { labels: [], datasets: [] },
            issue_resolved_by_officer_bar: { labels: [], datasets: [] },
            issue_resolved_by_officer_line: { labels: [], datasets: [] },

            // NEW: Role-based Data
            dashboard_type: 'default',
            filter_category: 'all', //Filter for Manager/CEO

            // Supervisor
            supervisor_total_tickets: 0,
            supervisor_fixed_issues: 0,
            supervisor_assigned_tickets: 0,
            supervisor_escalated_tickets: 0,
            supervisor_chart: { labels: [], datasets: [] },
            supervisor_assigned_city_ids: [],

            // Finance
            finance_total_tickets: 0,
            finance_fixed_tickets: 0,
            finance_chart: { labels: [], datasets: [] },

            // Logistics
            logistics_total_tickets: 0,
            logistics_fixed_tickets: 0,
            logistics_chart: { labels: [], datasets: [] },

            // Technical Support
            technical_total_tickets: 0,
            technical_in_progress_tickets: 0,
            technical_resolved_tickets: 0,
            technical_chart_pie: { labels: [], datasets: [] },
            technical_chart_bar: { labels: [], datasets: [] },
            technical_chart_line: { labels: [], datasets: [] },

            // Manager / CEO
            manager_total_tickets: 0,
            manager_in_progress_tickets: 0,
            manager_resolved_tickets: 0,
            manager_chart_pie: { labels: [], datasets: [] },
            manager_chart_bar: { labels: [], datasets: [] },
            manager_chart_line: { labels: [], datasets: [] },
            manager_escalation_domain: [], // New dynamic domain

            error: null,

            report_period: "none",
            date_from: null,
            date_to: null,
            report_stage_id: null,
            stage_options: [],
            report_tickets: [],
        });

        this.orm = useService("orm");
        this.actionService = useService("action");

        this.getLocationChart = (type) => {
            const map = {
                pie: this.state.issue_locations_pie,
                bar: this.state.issue_locations_bar,
                line: this.state.issue_locations_line,
            };
            return map[type] || { labels: [], datasets: [] };
        };

        this.getOfficerChart = (type) => {
            const map = {
                pie: this.state.issue_resolved_by_officer_pie,
                bar: this.state.issue_resolved_by_officer_bar,
                line: this.state.issue_resolved_by_officer_line,
            };
            return map[type] || { labels: [], datasets: [] };
        };

        this.getTechnicalChart = (type) => {
            const map = {
                pie: this.state.technical_chart_pie,
                bar: this.state.technical_chart_bar,
                line: this.state.technical_chart_line,
            };
            return map[type] || { labels: [], datasets: [] };
        };

        this.getManagerChart = (type) => {
            const map = {
                pie: this.state.manager_chart_pie,
                bar: this.state.manager_chart_bar,
                line: this.state.manager_chart_line,
            };
            return map[type] || { labels: [], datasets: [] };
        };

        this.safeChart = (config) => {
            if (!config || !Array.isArray(config.labels) || !config.labels.length) {
                return { labels: ["No data"], datasets: [{ data: [0] }] };
            }
            return config;
        };

        onWillStart(async () => {
            await this.getDates();
            await this.getDashboardData();
            await this.loadStageOptions();
        });
    }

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
            const result = await this.orm.call("ticket.helpdesk", "get_dashboard_data", [this.state.date, this.state.filter_category]);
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

            this.state.dashboard_type = result.dashboard_type || 'default';
            this.state.uid = result.uid;

            if (this.state.dashboard_type === 'supervisor') {
                this.state.supervisor_total_tickets = result.supervisor_total_tickets || 0;
                this.state.supervisor_fixed_issues = result.supervisor_fixed_issues || 0;
                this.state.supervisor_assigned_tickets = result.supervisor_assigned_tickets || 0;
                this.state.supervisor_escalated_tickets = result.supervisor_escalated_tickets || 0;
                this.state.supervisor_chart = safeChart(result.supervisor_chart);
                this.state.supervisor_assigned_city_ids = result.supervisor_assigned_city_ids || [];
            }
            else if (this.state.dashboard_type === 'finance') {
                this.state.finance_total_tickets = result.finance_total_tickets || 0;
                this.state.finance_fixed_tickets = result.finance_fixed_tickets || 0;
                this.state.finance_chart = safeChart(result.finance_chart);
            }
            else if (this.state.dashboard_type === 'logistics') {
                this.state.logistics_total_tickets = result.logistics_total_tickets || 0;
                this.state.logistics_fixed_tickets = result.logistics_fixed_tickets || 0;
                this.state.logistics_chart = safeChart(result.logistics_chart);
            }
            else if (this.state.dashboard_type === 'technical') {
                this.state.technical_total_tickets = result.technical_total_tickets || 0;
                this.state.technical_in_progress_tickets = result.technical_in_progress_tickets || 0;
                this.state.technical_resolved_tickets = result.technical_resolved_tickets || 0;
                this.state.technical_escalated_tickets = result.technical_escalated_tickets || 0; // escalated ticket count
                this.state.technical_chart_pie = safeChart(result.technical_chart_pie);
                this.state.technical_chart_bar = safeChart(result.technical_chart_bar);
                this.state.technical_chart_line = safeChart(result.technical_chart_line);
            }
            else if (this.state.dashboard_type === 'manager') {
                this.state.manager_total_tickets = result.manager_total_tickets || 0;
                this.state.manager_in_progress_tickets = result.manager_in_progress_tickets || 0;
                this.state.manager_resolved_tickets = result.manager_resolved_tickets || 0;
                this.state.manager_escalated_tickets = result.manager_escalated_tickets || 0; // Fixed: Assigning escalated count
                this.state.manager_escalation_domain = result.manager_escalation_domain || []; // Assigning dynamic domain
                this.state.manager_chart_pie = safeChart(result.manager_chart_pie);
                this.state.manager_chart_bar = safeChart(result.manager_chart_bar);
                this.state.manager_chart_line = safeChart(result.manager_chart_line);
            }
            else {
                // Default Dashboard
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
            }
        } catch (e) {
            console.error("Dashboard data error:", e);
            this.state.error = "Failed to load dashboard data";
        }
    }

    async onChangePeriod(ev) {
        this.state.period = ev.target.value;
        await this.getDates();
        await this.getDashboardData();
    }

    async onFilterChange(ev) {
        this.state.filter_category = ev.target.value;
        await this.getDashboardData();
    }

    onChartTypeChange() {
        const checked = [this.state.show_pie, this.state.show_bar, this.state.show_line].filter(Boolean).length;
        if (checked === 0) this.state.show_pie = true;
    }

    async loadStageOptions() {
        try {
            const stages = await this.orm.searchRead(
                "ticket.stage",
                [],
                ["id", "name"],
                { order: "sequence" }
            );
            this.state.stage_options = [
                { id: false, name: "All Statuses" },
                ...stages.map(s => ({ id: s.id, name: s.name }))
            ];
        } catch (e) {
            console.error("Failed to load stages", e);
        }
    }

    async loadReportData() {
        if (this.state.report_period === "none") {
            this.state.report_tickets = [];
            return;
        }

        // --- 1. Build domain ---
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
        if (this.state.report_stage_id) {
            domain.push(["stage_id", "=", this.state.report_stage_id]);
        }

        // --- 2. Fetch tickets ---
        const tickets = await this.orm.searchRead(
            "ticket.helpdesk",
            domain,
            [
                "id",
                "name",
                "subject",
                "location_id",
                "stage_id",
                "create_date",
                "end_date",
                "assigned_user_id",
            ],
            { limit: 500 }
        );

        if (!tickets.length) {
            this.state.report_tickets = [];
            return;
        }

        const ticketIds = tickets.map(t => t.id);

        // --- 3. Fetch tracking with CORRECT domain & fields ---
        const tracking = await this.orm.searchRead(
            "mail.tracking.value",
            [
                ["mail_message_id.model", "=", "ticket.helpdesk"],
                ["mail_message_id.res_id", "in", ticketIds],
                ["field_id.name", "=", "issue_fixed"],
                ["new_value_char", "=", "Yes"],
            ],
            ["mail_message_id"],
            { order: "id desc" }
        );

        // --- 4. Extract message IDs ---
        const messageIds = [...new Set(tracking.map(t => t.mail_message_id[0]))];

        let authorMap = {};
        if (messageIds.length) {
            const messages = await this.orm.searchRead(
                "mail.message",
                [["id", "in", messageIds]],
                ["id", "author_id"]
            );
            messages.forEach(m => {
                authorMap[m.id] = m.author_id?.[0] || false;
            });
        }

        // --- 5. Map: ticket_id → author_id (latest only) ---
        const resolverMap = {};
        tracking.forEach(tr => {
            const ticketId = tr.mail_message_id[1]; // res_id from mail_message_id relation
            const messageId = tr.mail_message_id[0];
            if (!resolverMap[ticketId]) {
                resolverMap[ticketId] = authorMap[messageId] || false;
            }
        });

        // --- 6. Build final rows ---
        this.state.report_tickets = tickets.map(t => {
            const resolverId = resolverMap[t.id];
            const resolved_by = resolverId
                ? { id: resolverId, name: this.orm.cache.get(resolverId, "res.users")?.name || "Unknown" }
                : t.assigned_user_id
                    ? { id: t.assigned_user_id[0], name: t.assigned_user_id[1] }
                    : null;

            return {
                ...t,
                location_id: t.location_id ? { name: t.location_id[1] } : null,
                stage_id: { name: t.stage_id[1] },
                resolved_by,
                end_date: t.end_date ? t.end_date.split(" ")[0] : null,
                create_date: t.create_date.split(" ")[0],
            };
        });
    }

    onStageChange(ev) {
        const val = ev.target.value;
        this.state.report_stage_id = val ? parseInt(val, 10) : null;
        this.loadReportData();
    }

    exportToExcel() {
        const data = this.state.report_tickets.map((t) => {
            const dueOn = t.end_date ? t.end_date.split(" ")[0] : "";
            return {
                "Ticket #": t.name || "",
                Subject: t.subject || "",
                Location: t.location_id?.name || "",
                Stage: t.stage_id.name || "",
                "Raised On": (t.create_date || "").split(" ")[0],
                "Resolved By": t.resolved_by?.name || "",
                "Due On": dueOn,
            };
        });

        const ws = XLSX.utils.json_to_sheet(data);
        const wb = XLSX.utils.book_new();
        XLSX.utils.book_append_sheet(wb, ws, "Tickets");
        XLSX.writeFile(wb, `Helpdesk_Report_${new Date().toISOString().split("T")[0]}.xlsx`);
    }

    async openReportWizard() {
        if (this.state.report_period === "none") return;

        let date_from = null, date_to = null;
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
                [
                    this.state.report_period,
                    date_from,
                    date_to,
                    this.state.report_stage_id || false
                ]
            );
            if (action) {
                this.actionService.doAction(action);
            }
        } catch (err) {
            const msg = err.message?.data?.message || err.message || "Failed to generate PDF";
            console.error("PDF Generation Error:", err);
            this.env.services.notification.add(`PDF Failed: ${msg}`, { type: "danger" });
        }
    }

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

    // --- Supervisor ---
    viewSupervisorTotalTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Tickets from My Location",
            res_model: "ticket.helpdesk",
            domain: [["location_id", "in", this.state.supervisor_assigned_city_ids]],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    viewSupervisorFixedTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Fixed Issues",
            res_model: "ticket.helpdesk",
            domain: [
                ["location_id", "in", this.state.supervisor_assigned_city_ids],
                ["issue_fixed", "=", "yes"]
            ],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    viewSupervisorAssignedTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Forwarded/Assigned Tickets",
            res_model: "ticket.helpdesk",
            domain: [
                ["assigned_user_id", "=", this.state.uid],
                ["stage_id.name", "!=", "Draft"]
            ],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    viewSupervisorEscalatedTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Escalated Tickets",
            res_model: "ticket.helpdesk",
            domain: [
                "&",
                "|",
                "|",
                ["escalated", "=", true],
                ["forwarded_to_manager", "=", true],
                ["submitted_to_finance", "=", true],
                "|",
                ["location_id", "in", this.state.supervisor_assigned_city_ids],
                ["assigned_user_id", "=", this.state.uid]
            ],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };
    // --- Finance ---
    viewFinanceTotalTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Finance Tickets",
            res_model: "ticket.helpdesk",
            domain: [["category_id.name", "=", "Finance"]],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    viewFinanceResolvedTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Resolved Finance Tickets",
            res_model: "ticket.helpdesk",
            domain: [
                ["category_id.name", "=", "Finance"],
                ["stage_id.name", "in", ["Done", "Closed"]]
            ],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    // --- Logistics ---
    viewLogisticsTotalTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Logistics Tickets",
            res_model: "ticket.helpdesk",
            domain: [["logistics_category", "!=", false]],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    viewLogisticsResolvedTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Resolved Logistics Tickets",
            res_model: "ticket.helpdesk",
            domain: [
                ["logistics_category", "!=", false],
                ["stage_id.name", "in", ["Done", "Closed"]]
            ],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    // --- Technical Support ---
    viewTechnicalTotalTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Technical Tickets",
            res_model: "ticket.helpdesk",
            domain: [["category_id.code", "=", "TECH"]],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    viewTechnicalEscalatedTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Escalated Technical Tickets",
            res_model: "ticket.helpdesk",
            domain: [
                ["category_id.code", "=", "TECH"],
                ["escalated", "=", true]
            ], views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    viewTechnicalResolvedTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Resolved Technical Tickets",
            res_model: "ticket.helpdesk",
            domain: [
                ["category_id.code", "=", "TECH"],
                ["stage_id.name", "in", ["Done", "Closed"]]
            ],
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };
    // -------------------------------------------------------------------------
    // Manager / CEO Navigation
    // -------------------------------------------------------------------------
    getManagerDomain(baseDomain = []) {
        // Special Handling for Logistics (field-based, not category_id)
        if (this.state.filter_category === 'logistics') {
            return [...baseDomain, ["logistics_category", "!=", false]];
        }

        const categoryMap = {
            'tech': 'Technical',
            'finance': 'Finance',
            // 'logistics' removed from map as it's handled above
            'admin': 'Admin'
        };
        const category = categoryMap[this.state.filter_category];
        if (category) {
            return [...baseDomain, ["category_id.name", "=", category]];
        }
        return baseDomain;
    }

    viewManagerTotalTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "All Reported Issues",
            res_model: "ticket.helpdesk",
            domain: this.getManagerDomain(),
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    viewManagerInProgressTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Issues In Progress",
            res_model: "ticket.helpdesk",
            domain: this.getManagerDomain([["stage_id.name", "=", "In Progress"]]),
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    viewManagerResolvedTickets = () => {
        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Resolved Issues",
            res_model: "ticket.helpdesk",
            domain: this.getManagerDomain([["stage_id.name", "in", ["Done", "Closed"]]]),
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };

    viewManagerEscalatedTickets = () => {
        // Use the domain calculated by the backend for exact consistency
        const domain = this.state.manager_escalation_domain && this.state.manager_escalation_domain.length
            ? this.state.manager_escalation_domain
            : this.getManagerDomain(["forwarded_to_manager", "=", true]); // Fallback

        this.actionService.doAction({
            type: "ir.actions.act_window",
            name: "Escalated Tickets",
            res_model: "ticket.helpdesk",
            domain: domain,
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
            view_mode: "kanban,list,form",
            target: "current",
        });
    };
}

actionRegistry.add("helpdesk.dashboard", HelpdeskDashboard);
