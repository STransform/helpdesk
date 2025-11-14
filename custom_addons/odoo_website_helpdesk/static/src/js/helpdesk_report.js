/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onWillStart } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

const actionRegistry = registry.category("actions");

export class HelpdeskReport extends Component {
    static template = "helpdesk.Report";   // <-- new QWeb template (see step 2)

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

        const tickets = await this.orm.searchRead(
            "ticket.helpdesk",
            domain,
            [
                "id","name","subject","location_id","stage_id",
                "create_date","end_date","assigned_user_id",
            ],
            { limit: 500 }
        );

        if (!tickets.length) {
            this.state.report_tickets = [];
            return;
        }

        const ticketIds = tickets.map(t => t.id);

        // ----- resolver (same logic you already wrote) -----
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

        const messageIds = [...new Set(tracking.map(t => t.mail_message_id[0]))];
        const authorMap = {};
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

        const resolverMap = {};
        tracking.forEach(tr => {
            const ticketId = tr.mail_message_id[1];
            const messageId = tr.mail_message_id[0];
            if (!resolverMap[ticketId]) {
                resolverMap[ticketId] = authorMap[messageId] || false;
            }
        });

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
        const data = this.state.report_tickets.map(t => ({
            "Ticket #": t.name || "",
            Subject: t.subject || "",
            Location: t.location_id?.name || "",
            Status: t.stage_id.name || "",
            "Raised On": t.create_date,
            "Resolved By": t.resolved_by?.name || "",
            "Due On": t.end_date || "",
        }));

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
                this.notification.add("Please select both dates.", { type: "warning" });
                return;
            }
            date_from = this.state.date_from;
            date_to   = this.state.date_to;
        } else {
            const days = parseInt(this.state.report_period, 10);
            const d = new Date();
            d.setDate(d.getDate() - days);
            date_from = d.toISOString().split("T")[0];
            date_to   = today;
        }

        try {
            const action = await this.orm.call(
                "ticket.helpdesk",
                "action_print_dashboard_report",
                [this.state.report_period, date_from, date_to, this.state.report_stage_id || false]
            );
            if (action) this.actionService.doAction(action);
        } catch (err) {
            const msg = err.message?.data?.message || err.message || "Failed to generate PDF";
            this.notification.add(`PDF Failed: ${msg}`, { type: "danger" });
        }
    }
}

actionRegistry.add("helpdesk.report", HelpdeskReport);