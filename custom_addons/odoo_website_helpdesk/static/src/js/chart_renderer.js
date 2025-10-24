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
        console.log("Rendering chart with config:", this.props.config);
        if (!this.props.config || !this.props.config.labels || !this.props.config.datasets) {
            console.warn("Invalid chart config: missing config, labels, or datasets");
            this.chartRef.el.innerHTML = "<p class='no-data-message'>No data available for chart</p>";
            return;
        }
        if (!this.props.config.labels.length) {
            console.warn(`No data provided for ${this.props.title} chart`);
            this.chartRef.el.innerHTML = `<p class='no-data-message'>No data available for ${this.props.title}</p>`;
            return;
        }
        new Chart(this.chartRef.el, {
            type: this.props.type,
            data: this.props.config,
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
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
                scales: this.props.type === 'bar' ? {
                    x: {
                        title: {
                            display: true,
                            text: 'Locations',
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
                            }
                        }
                    }
                } : this.props.type === 'line' ? {
                    x: {
                        title: {
                            display: true,
                            text: 'Locations',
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
                            }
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
                            }
                        }
                    }
                } : {} // No scales for pie chart
            }
        });
    }
}

ChartRenderer.template = "helpdesk.ChartRenderer";