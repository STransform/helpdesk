/** @odoo-module **/

import { Component } from "@odoo/owl";
import { loadJS } from "@web/core/assets";

const { onWillStart, useRef, onMounted } = owl;

export class ChartRenderer extends Component {
    static template = "helpdesk.ChartRenderer";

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
        const config = this.props.config || { labels: [], datasets: [] };
        const title = this.props.title || "Chart";

        // -----------------------------------------------------------------
        // STRONG EMPTY DATA GUARD – Prevents blank canvas
        // -----------------------------------------------------------------
        const hasLabels = Array.isArray(config.labels) && config.labels.length > 0;
        const hasData = Array.isArray(config.datasets) && config.datasets.some(ds =>
            Array.isArray(ds.data) && ds.data.length > 0
        );

        if (!hasLabels || !hasData) {
            this.chartRef.el.innerHTML = `
                <div class="d-flex align-items-center justify-content-center h-100 text-muted">
                    <em>No data available for ${title}</em>
                </div>
            `;
            return;
        }

        // -----------------------------------------------------------------
        // Normalize datasets – ensure label, color, etc.
        // -----------------------------------------------------------------
        const normalizedDatasets = config.datasets.map((ds, i) => ({
            label: ds.label || `Series ${i + 1}`,
            data: Array.isArray(ds.data) ? ds.data : [],
            backgroundColor: ds.backgroundColor || '#36A2EB',
            borderColor: ds.borderColor || '#36A2EB',
            borderWidth: ds.borderWidth ?? 2,
            fill: ds.fill ?? false,
            tension: ds.tension ?? 0.1,
            pointRadius: ds.pointRadius ?? 4,
            pointHoverRadius: ds.pointHoverRadius ?? 6,
        }));

        // -----------------------------------------------------------------
        // Final safe config
        // -----------------------------------------------------------------
        const safeConfig = {
            labels: config.labels,
            datasets: normalizedDatasets
        };

        try {
            new Chart(this.chartRef.el, {
                type: this.props.type,
                data: safeConfig,
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom',
                            labels: {
                                font: { size: 12 },
                                usePointStyle: true,
                                padding: 15
                            }
                        },
                        title: {
                            display: true,
                            text: title,
                            font: { size: 16, weight: 'bold' },
                            padding: { top: 10, bottom: 20 },
                            color: '#333'
                        },
                        tooltip: {
                            callbacks: {
                                label: (ctx) => `${ctx.dataset.label}: ${ctx.raw}`
                            }
                        }
                    },
                    scales: (this.props.type === 'bar' || this.props.type === 'line') ? {
                        x: {
                            title: {
                                display: true,
                                text: title.includes('Officer') ? 'Officers' : 'Locations',
                                font: { size: 14 }
                            },
                            ticks: {
                                autoSkip: false,
                                maxRotation: 45,
                                minRotation: 0,
                                font: { size: 12 },
                                padding: 10
                            },
                            grid: { display: false }
                        },
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: 'Tickets',
                                font: { size: 14 }
                            },
                            ticks: {
                                stepSize: 1,
                                font: { size: 12 },
                                callback: (value) => Number.isInteger(value) ? value : null
                            },
                            grid: { color: '#e9ecef' }
                        }
                    } : {}, // No scales for pie/doughnut
                    elements: {
                        line: {
                            tension: 0.1,
                            borderWidth: 2,
                            pointRadius: 4,
                            pointHoverRadius: 6
                        }
                    },
                    animation: {
                        duration: 800,
                        easing: 'easeOutQuart'
                    }
                }
            });
        } catch (error) {
            console.error(`Error rendering ${title} chart:`, error);
            this.chartRef.el.innerHTML = `
                <div class="d-flex align-items-center justify-content-center h-100 text-danger">
                    <em>Error rendering chart</em>
                </div>
            `;
        }
    }
}