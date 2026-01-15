/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";
import { rpc } from "@web/core/network/rpc";

publicWidget.registry.HardwareSupportForm = publicWidget.Widget.extend({
    selector: '#hardware_ticket_form',

    events: {
        'change select[name="customer_id"]': '_onCustomerChange',
        'change .product-checkbox': '_onProductChange',
    },

    start() {
        this._super(...arguments);
        console.log("[HardwareSupport] Widget STARTED – selector matched:", !!this.el);

        const customerId = this.$('select[name="customer_id"]').val();
        if (customerId) {
            console.log("[HardwareSupport] Pre-fetch for existing customer:", customerId);
            this._fetchProducts(customerId);
        }
    },

    _onCustomerChange(ev) {
        const customerId = ev.currentTarget.value;
        console.log("[HardwareSupport] Customer changed →", customerId);
        this._fetchProducts(customerId);
    },

    _fetchProducts(customerId) {
        if (!customerId) {
            this.$('#product_section').hide();
            this.$('#product_list').empty();
            this.$('#total_price').text('0.00');
            return;
        }

        const $section = this.$('#product_section');
        const $list = this.$('#product_list');

        $section.show();
        $list.html('<p class="text-center text-muted">Loading products...</p>');

        rpc('/helpdesk/hardware/get_products', {
            customer_id: parseInt(customerId, 10)
        }).then((result) => {
            console.log("[HardwareSupport] Products fetched:", result);

            $list.empty();

            if (!result || result.length === 0) {
                $list.html('<p class="text-muted text-center">No purchased products found.</p>');
            } else {
                result.forEach((p) => {
                    const price = p.price ? `(${p.price})` : '';
                    const serial = p.serial ? ` — SN: ${p.serial}` : '';

                    const $item = $(`
                        <div class="form-check mb-2">
                            <input class="form-check-input product-checkbox" type="checkbox"
                                   name="product_ids" value="${p.id}" data-price="${p.price || 0}">
                            <label class="form-check-label">
                                ${p.name} <span class="text-muted small">${price}</span>${serial}
                            </label>
                        </div>
                    `);
                    $list.append($item);
                });
            }
            this._updateTotal();
        }).catch((err) => {
            console.error("[HardwareSupport] RPC error:", err);
            $list.html('<p class="text-danger text-center">Error loading products (check console & logs)</p>');
        });
    },

    _onProductChange() {
        this._updateTotal();
    },

    _updateTotal() {
        let total = 0;
        this.$('.product-checkbox:checked').each((i, el) => {
            total += parseFloat($(el).data('price') || 0);
        });
        this.$('#total_price').text(total.toFixed(2));
        console.log("[HardwareSupport] Total →", total);
    },
});