/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onWillStart } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

const actionRegistry = registry.category("actions");

/**
 * Main OWL Component for Software Ticket Report Dashboard
 */
export class SoftwareHelpdeskReport extends Component {
    static template = "odoo_website_helpdesk.SoftwareReport";

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.notification = useService("notification");

        // Reactive state
        this.state = useState({
            report_period: "none",
            date_from: null,
            date_to: null,
            report_stage_id: null,
            stage_options: [],
            report_tickets: [],
        });

        // Load stages on component start
        onWillStart(async () => {
            await this.loadStageOptions();
        });
    }

    /** Load ticket stages for the filter dropdown */
    async loadStageOptions() {
        const stages = await this.orm.searchRead(
            "ticket.stage",
            [],
            ["id", "name"],
            { order: "sequence" }
        );

        this.state.stage_options = [
            { id: false, name: "All Statuses" },
            ...stages.map((s) => ({ id: s.id, name: s.name })),
        ];
    }

    /** Main function to fetch and process ticket data */
    async loadReportData() {
        if (this.state.report_period === "none") {
            this.state.report_tickets = [];
            return;
        }

        const projectTypeMap = {
            in_house: "In-House Project",
            outsourced: "Outsourced Project",
        };

        let domain = [];

        // Build date domain
        if (this.state.report_period === "custom") {
            if (!this.state.date_from || !this.state.date_to) {
                return; // Wait for user to fill both dates
            }
            domain = [
                ["create_date", ">=", this.state.date_from],
                ["create_date", "<=", this.state.date_to + " 23:59:59"],
            ];
        } else {
            const days = parseInt(this.state.report_period, 10);
            const d = new Date();
            d.setDate(d.getDate() - days);
            const fromDate = d.toISOString().split("T")[0];
            domain = [["create_date", ">=", fromDate]];
        }

        // Add stage filter if selected
        if (this.state.report_stage_id) {
            domain.push(["stage_id", "=", this.state.report_stage_id]);
        }

        // Fetch tickets
        const tickets = await this.orm.searchRead(
            "ticket.helpdesk.software",
            domain,
            ["id", "name", "subject", "customer_name", "project_type", "stage_id", "create_date", "assigned_user_id"],
            { limit: 500 }
        );

        if (!tickets.length) {
            this.state.report_tickets = [];
            return;
        }

        // Enrich data for display
        this.state.report_tickets = tickets.map((t) => ({
            ...t,
            project_type_display: projectTypeMap[t.project_type] || t.project_type || "-",
            stage_name: t.stage_id ? t.stage_id[1] : "-",
            create_date: t.create_date ? t.create_date.split(" ")[0] : "-",
            resolved_by_name: t.assigned_user_id ? t.assigned_user_id[1] : "-",
        }));
    }

    /** Handle stage filter change */
    onStageChange(ev) {
        const val = ev.target.value;
        this.state.report_stage_id = val ? parseInt(val, 10) : false;
        this.loadReportData();
    }

    /** Export current data to Excel */
    exportToExcel() {
        if (!this.state.report_tickets.length) {
            this.notification.add("No data to export.", { type: "warning" });
            return;
        }

        const data = this.state.report_tickets.map((t) => ({
            "Ticket #": t.name || "",
            Subject: t.subject || "",
            Customer: t.customer_name || "",
            "Project Type": t.project_type_display,
            Status: t.stage_name,
            "Raised On": t.create_date,
            "Assigned/Resolved By": t.resolved_by_name,
        }));

        if (typeof XLSX === "undefined") {
            this.notification.add("XLSX library not loaded.", { type: "danger" });
            return;
        }

        const ws = XLSX.utils.json_to_sheet(data);
        const wb = XLSX.utils.book_new();
        XLSX.utils.book_append_sheet(wb, ws, "Software Tickets");
        XLSX.writeFile(wb, `Software_Ticket_Report_${new Date().toISOString().split("T")[0]}.xlsx`);
    }

    /** Open PDF report wizard (calls Python method) */
    async openReportWizard() {
        if (this.state.report_period === "none") {
            return;
        }

        let date_from = null;
        let date_to = null;
        const today = new Date().toISOString().split("T")[0];

        if (this.state.report_period === "custom") {
            if (!this.state.date_from || !this.state.date_to) {
                this.notification.add("Please select both start and end dates.", { type: "warning" });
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
                "ticket.helpdesk.software",
                "action_print_dashboard_report",
                [this.state.report_period, date_from, date_to, this.state.report_stage_id || false]
            );
            if (action) {
                this.actionService.doAction(action);
            }
        } catch (err) {
            console.error(err);
            this.notification.add("Failed to generate PDF report.", { type: "danger" });
        }
    }
}

// Register the client action
actionRegistry.add("software_helpdesk.report", SoftwareHelpdeskReport);