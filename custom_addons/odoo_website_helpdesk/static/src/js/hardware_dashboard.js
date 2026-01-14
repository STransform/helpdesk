/** @odoo-module */

import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
const { Component, onWillStart, useState } = owl;

import { Card } from "./card"; // Assuming these exist from other dashboards
import { ChartRenderer } from "./chart_renderer";

export class HardwareDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.user = useService("user");

        this.state = useState({
            total: 0,
            draft: 0,
            in_progress: 0,
            resolved: 0,
            
            show_pie: true,
            show_bar: true,
            
            by_stage: { labels: [], datasets: [] },
            
            dashboard_mode: 'general', // sales, maintenance, finance, manager, ceo
        });

        onWillStart(async () => {
             await this.loadData();
        });
    }

    async loadData() {
        // Fetch Tickets
        const domain = []; // base domain
        const tickets = await this.orm.searchRead("ticket.helpdesk.hardware", domain, ["stage_id"]);
        
        // Calculate Metrics
        this.state.total = tickets.length;
        this.state.draft = tickets.filter(t => t.stage_id[1] === 'Draft').length; // Assuming 'Draft' name or we can use XML ID logic if returned
        this.state.in_progress = tickets.filter(t => t.stage_id[1] === 'In Progress').length;
        this.state.resolved = tickets.filter(t => ['Done', 'Closed', 'Solved'].includes(t.stage_id[1])).length;
        
        // Charts Data
        const stages = {};
        tickets.forEach(t => {
            const stageName = t.stage_id[1];
            stages[stageName] = (stages[stageName] || 0) + 1;
        });
        
        this.state.by_stage = {
            labels: Object.keys(stages),
            datasets: [{
                label: 'Tickets',
                data: Object.values(stages),
                backgroundColor: ['#6f42c1', '#007bff', '#28a745', '#ffc107', '#dc3545']
            }]
        };
    }
    
    // Actions
    viewAllTickets() {
        this.action.doAction('odoo_website_helpdesk.action_ticket_helpdesk_hardware');
    }
    viewDraft() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            res_model: 'ticket.helpdesk.hardware',
            view_mode: 'list,form',
            domain: [['stage_id.name', '=', 'Draft']],
            name: 'Draft Tickets'
        });
    }
     viewInProgress() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            res_model: 'ticket.helpdesk.hardware',
            view_mode: 'list,form',
            domain: [['stage_id.name', '=', 'In Progress']],
            name: 'In Progress Tickets'
        });
    }
     viewResolved() {
        this.action.doAction({
            type: 'ir.actions.act_window',
            res_model: 'ticket.helpdesk.hardware',
            view_mode: 'list,form',
            domain: [['stage_id.name', 'in', ['Done', 'Closed']]],
            name: 'Resolved Tickets'
        });
    }

    onChartTypeChange() {
        // Trigger re-render if needed, handled by useState
    }
}

HardwareDashboard.template = "odoo_website_helpdesk.HardwareDashboard";
HardwareDashboard.components = { Card, ChartRenderer };

registry.category("actions").add("hardware.portal.dashboard", HardwareDashboard);
