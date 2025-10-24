/** @odoo-module **/

import { Component } from "@odoo/owl";
import { loadJS } from "@web/core/assets";

const { onWillStart, useRef, onMounted } = owl;

export class ChartRenderer extends Component {
    setup() {
        this.chartRef = useRef('chart');
        onWillStart(async () => {
            try {
                await loadJS('/odoo_website_helpdesk/static/lib/chart.min.js');
            } catch (error) {
                console.error("Error loading Chart.js", error);
            }
        });
        onMounted(() => this.renderChart());
    }

    renderChart() {
        new Chart(this.chartRef.el, {
            type: this.props.type,
            data: this.props.config,
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'bottom',
                    },
                    title: {
                        display: true,
                        text: this.props.title,
                    }
                },
                scales: this.props.type === 'bar' ? {
                    y: {
                        beginAtZero: true,
                        position: 'left',
                    },
                    y1: {
                        beginAtZero: true,
                        position: 'right',
                        grid: {
                            drawOnChartArea: false
                        }
                    }
                } : {}
            }
        });
    }
}

ChartRenderer.template = "helpdesk.ChartRenderer";