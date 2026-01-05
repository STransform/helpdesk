/** @odoo-module **/

import { Component } from "@odoo/owl";
import { loadJS } from "@web/core/assets";

const { onWillStart, useRef, onMounted, onPatched, onWillUnmount } = owl;

export class ChartRenderer extends Component {
    static template = "helpdesk.ChartRenderer";

    setup() {
        this.chartRef = useRef('chart');
        this.chartInstance = null;

        // Load Chart.js from CDN (reliable and always works)
        onWillStart(async () => {
            await loadJS("https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js");
        });

        onMounted(() => this.renderChart());
        onPatched(() => this.renderChart());
        onWillUnmount(() => {
            if (this.chartInstance) {
                this.chartInstance.destroy();
                this.chartInstance = null;
            }
        });
    }

    renderChart() {
        if (!this.chartRef.el) return;

        let config = this.props.config || { labels: [], datasets: [] };
        config = JSON.parse(JSON.stringify(config)); // Deep copy

        const title = this.props.title || "Chart";

        // Check if there's actual data
        const hasLabels = Array.isArray(config.labels) && config.labels.length > 0;
        const hasData = config.datasets && config.datasets.some(ds => Array.isArray(ds.data) && ds.data.length > 0);

        if (!hasLabels || !hasData) {
            this.chartRef.el.innerHTML = `
                <div class="d-flex align-items-center justify-content-center h-100 text-muted">
                    <em>No data available for ${title}</em>
                </div>
            `;
            return;
        }

        // Normalize datasets
        const normalizedDatasets = (config.datasets || []).map((ds, i) => ({
            label: ds.label || `Series ${i + 1}`,
            data: ds.data || [],
            backgroundColor: ds.backgroundColor || '#4361ee',
            borderColor: ds.borderColor || '#4361ee',
            borderWidth: ds.borderWidth ?? 2,
            fill: ds.fill ?? false,
            tension: ds.tension ?? 0.4,
            pointRadius: 6,
            pointHoverRadius: 9,
        }));

        const safeConfig = {
            labels: config.labels,
            datasets: normalizedDatasets
        };

        // Destroy old chart
        if (this.chartInstance) {
            this.chartInstance.destroy();
        }

        try {
            this.chartInstance = new Chart(this.chartRef.el, {
                type: this.props.type,
                data: safeConfig,
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { position: 'bottom' },
                        title: {
                            display: true,
                            text: title,
                            font: { size: 16, weight: 'bold' },
                            color: '#333'
                        }
                    },
                    animation: { duration: 800 }
                }
            });
        } catch (error) {
            console.error("Chart rendering error:", error);
            this.chartRef.el.innerHTML = `
                <div class="d-flex align-items-center justify-content-center h-100 text-danger">
                    <em>Error loading chart</em>
                </div>
            `;
        }
    }
}