/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onWillStart } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

const actionRegistry = registry.category("actions");

export class SoftwareHelpdeskReport extends Component {
    static template = "odoo_website_helpdesk.SoftwareReport";

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        this.notification = useService("notification");

        this.state = useState({
            report_period: "none",
            date_from: null,
            date_to: null,
            report_stage_id: null,
            stage_options: [],
            report_tickets: [],
        });

        onWillStart(async () => {
            await this.loadStageOptions();
        });
    }

    async loadStageOptions() {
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
    }

    async loadReportData() {
        if (this.state.report_period === "none") {
            this.state.report_tickets = [];
            return;
        }

        const dict_project_type = {
            'in_house': 'In-House Project',
            'outsourced': 'Outsourced Project',
        };

        let domain = [];
        if (this.state.report_period === "custom") {
            if (!this.state.date_from || !this.state.date_to) {
                return;
            }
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

        const tickets = await this.orm.searchRead(
            "ticket.helpdesk.software",
            domain,
            [
                "id",
                "name",
                "assigned_user_id"
            ],
            { limit: 500 }
        );

        if (!tickets.length) {
            this.state.report_tickets = [];
            return;
        }

        // Map tickets with display values
        this.state.report_tickets = tickets.map(t => ({
            ...t,
            project_type_display: dict_project_type[t.project_type] || t.project_type || '-',
            stage_name: t.stage_id ? t.stage_id[1] : '-',
            create_date: t.create_date ? t.create_date.split(" ")[0] : '-',
            resolved_by_name: t.assigned_user_id ? t.assigned_user_id[1] : '-',
            resolved_date: '-',
        }));
    }

    onStageChange(ev) {
        const val = ev.target.value;
        this.state.report_stage_id = val ? parseInt(val, 10) : false;
        this.loadReportData();
    }

    exportToExcel() {
        if (!this.state.report_tickets.length) {
            this.notification.add("No data to export.", { type: "warning" });
            return;
        }

        const data = this.state.report_tickets.map(t => ({
            "Ticket #": t.name || "",
            Subject: t.subject || "",
            Customer: t.customer_name || "",
            "Project Type": t.project_type_display,
            Status: t.stage_name,
            "Raised On": t.create_date,
            "Assigned/Resolved By": t.resolved_by_name,
        }));

        if (typeof XLSX !== 'undefined') {
            const ws = XLSX.utils.json_to_sheet(data);
            const wb = XLSX.utils.book_new();
            XLSX.utils.book_append_sheet(wb, ws, "Software Tickets");
            XLSX.writeFile(wb, `Software_Ticket_Report_${new Date().toISOString().split("T")[0]}.xlsx`);
        } else {
            this.notification.add("XLSX library not loaded.", { type: "danger" });
        }
    }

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

actionRegistry.add("software_helpdesk.report", SoftwareHelpdeskReport);
