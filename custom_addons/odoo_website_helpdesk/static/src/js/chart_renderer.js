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
        console.log("Rendering chart with config:", this.props.config);
        if (!this.props.config || !this.props.config.labels || !this.props.config.datasets || !this.props.config.labels.length) {
            console.warn(`No data provided for ${this.props.title} chart`);
            this.chartRef.el.innerHTML = `<p class='no-data-message'>No data available for ${this.props.title}</p>`;
            return;
        }

        try {
            new Chart(this.chartRef.el, {
                type: this.props.type,
                data: this.props.config,
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom',
                            labels: {
                                font: {
                                    size: 12
                                }
                            }
                        },
                        title: {
                            display: true,
                            text: this.props.title,
                            font: {
                                size: 16
                            }
                        },
                        tooltip: {
                            callbacks: {
                                label: (context) => `${context.dataset.label}: ${context.raw}`
                            }
                        }
                    },
                    scales: this.props.type === 'bar' || this.props.type === 'line' ? {
                        x: {
                            title: {
                                display: true,
                                text: this.props.title.includes('Officer') ? 'Officers' : 'Locations',
                                font: {
                                    size: 14
                                }
                            },
                            ticks: {
                                autoSkip: false,
                                maxRotation: 45,
                                minRotation: 0,
                                font: {
                                    size: 12
                                },
                                padding: 10
                            }
                        },
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: 'Tickets',
                                font: {
                                    size: 14
                                }
                            },
                            ticks: {
                                stepSize: 1,
                                font: {
                                    size: 12
                                },
                                callback: (value) => Number.isInteger(value) ? value : null // Ensure integer ticks
                            }
                        }
                    } : {}, // No scales for pie chart
                    elements: {
                        line: {
                            tension: 0.1, // Smooth lines
                            borderWidth: 2,
                            pointRadius: 4,
                            pointHoverRadius: 6
                        }
                    }
                }
            });
        } catch (error) {
            console.error(`Error rendering ${this.props.title} chart:`, error);
            this.chartRef.el.innerHTML = `<p class='no-data-message'>Error rendering ${this.props.title}</p>`;
        }
    }
}