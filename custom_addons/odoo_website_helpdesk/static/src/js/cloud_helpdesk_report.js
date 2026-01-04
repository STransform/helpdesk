/** @odoo-module **/
import { registry } from "@web/core/registry";
import { Component, useState, onWillStart } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

const actionRegistry = registry.category("actions");

export class CloudHelpdeskReport extends Component {
    static template = "odoo_website_helpdesk.CloudReport";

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
            { id: false, name: "All Stages" },
            ...stages.map(s => ({ id: s.id, name: s.name }))
        ];
    }

    async loadReportData() {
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
            const fromDate = d.toISOString().split("T")[0];
            domain = [["create_date", ">=", fromDate]];
        }

        if (this.state.report_stage_id) {
            domain.push(["stage_id", "=", this.state.report_stage_id]);
        }

        const tickets = await this.orm.searchRead(
            "ticket.helpdesk.cloud",
            domain,
            ["id", "name", "subject", "customer_name", "project_name", "tenant_id", "issue_type", "severity", "stage_id", "create_date", "assigned_user_id"],
            { limit: 1000 }
        );

        const issueTypeMap = {
            'technical': 'Technical Issue',
            'financial': 'Financial Issue',
            'management': 'Management Issue'
        };

        this.state.report_tickets = tickets.map(t => ({
            ...t,
            issue_type_display: issueTypeMap[t.issue_type] || t.issue_type || '-',
            stage_name: t.stage_id ? t.stage_id[1] : '-',
            create_date: t.create_date ? t.create_date.split(" ")[0] : '-',
            assigned_user_name: t.assigned_user_id ? t.assigned_user_id[1] : '-',
        }));
    }

    onStageChange(ev) {
        this.state.report_stage_id = ev.target.value ? parseInt(ev.target.value, 10) : false;
        this.loadReportData();
    }

    async exportToExcel() {
        if (!this.state.report_tickets.length) {
            this.notification.add("No data to export.", { type: "warning" });
            return;
        }

        const data = this.state.report_tickets.map(t => ({
            "Ticket #": t.name,
            "Subject": t.subject || "-",
            "Customer": t.customer_name || "-",
            "Project Name": t.project_name || "-",
            "Tenant ID": t.tenant_id || "-",
            "Issue Type": t.issue_type_display,
            "Severity": t.severity || "normal",
            "Status": t.stage_name,
            "Raised On": t.create_date,
            "Assigned To": t.assigned_user_name,
        }));

        if (typeof XLSX === "undefined") {
            this.notification.add("XLSX library not available.", { type: "danger" });
            return;
        }

        const ws = XLSX.utils.json_to_sheet(data);
        const wb = XLSX.utils.book_new();
        XLSX.utils.book_append_sheet(wb, ws, "Cloud Tickets");
        XLSX.writeFile(wb, `Cloud_Ticket_Report_${new Date().toISOString().split("T")[0]}.xlsx`);
    }

    async openReportWizard() {
        if (this.state.report_period === "none") return;

        let date_from = null;
        let date_to = null;
        if (this.state.report_period === "custom") {
            if (!this.state.date_from || !this.state.date_to) {
                this.notification.add("Select both dates.", { type: "warning" });
                return;
            }
            date_from = this.state.date_from;
            date_to = this.state.date_to;
        } else {
            const days = parseInt(this.state.report_period, 10);
            const d = new Date();
            d.setDate(d.getDate() - days);
            date_from = d.toISOString().split("T")[0];
            date_to = new Date().toISOString().split("T")[0];
        }

        const action = await this.orm.call(
            "ticket.helpdesk.cloud",
            "action_print_dashboard_report",
            [this.state.report_period, date_from, date_to, this.state.report_stage_id || false]
        );
        if (action) this.actionService.doAction(action);
    }
}

actionRegistry.add("cloud_helpdesk.report", CloudHelpdeskReport);