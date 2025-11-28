/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.LogisticSupportForm = publicWidget.Widget.extend({
    selector: '#Supervisor_Ticket_form',
    events: {
        'change select[name="logistics_category"]': '_onCategoryChange',
        'input input[name="quantity"]': '_onQuantityInput',
        'change input[name="quantity"]': '_validateQuantity',
        'click .s_website_form_send': '_onSubmitClick',
    },

    start: function () {
        this._onCategoryChange();
        return this._super.apply(this, arguments);
    },

    _onCategoryChange: function () {
        var category = this.$('select[name="logistics_category"]').val();

        // Hide all conditional fields first
        this.$('#field_consent_form_type').addClass('d-none');
        this.$('#field_device_name').addClass('d-none');
        this.$('#field_officer_name').addClass('d-none');
        this.$('#field_location_to').addClass('d-none');
        this.$('#field_kit_type').addClass('d-none');
        this.$('#field_kit_number').addClass('d-none');

        // Show based on selection
        if (category === 'consent_form_type') {
            this.$('#field_consent_form_type').removeClass('d-none');
        } else if (category === 'failed_device') {
            this.$('#field_device_name').removeClass('d-none');
            this.$('#field_officer_name').removeClass('d-none');
            this.$('#field_kit_type').removeClass('d-none');
            this.$('#field_kit_number').removeClass('d-none');
        } else if (category === 'kit_transportation') {
            this.$('#field_location_to').removeClass('d-none');
            this.$('#field_kit_type').removeClass('d-none');
            this.$('#field_kit_number').removeClass('d-none');
        }
    },

    _onSubmitClick: function (ev) {
        var validQuantity = this._validateQuantity();

        if (!validQuantity) {
            ev.preventDefault();
            ev.stopImmediatePropagation();
            return false;
        }
    },

    _onQuantityInput: function (ev) {
        $(ev.target).removeClass('is-invalid');
        $(ev.target).next('.custom-error-message').remove();
    },

    _validateQuantity: function () {
        var $input = this.$('input[name="quantity"]');
        var value = $input.val();

        // Remove existing error
        $input.next('.custom-error-message').remove();

        if (value && (isNaN(value) || parseFloat(value) <= 0)) {
            $input.addClass('is-invalid');
            $input.after('<div class="custom-error-message text-danger small mt-1">Quantity must be greater than zero.</div>');
            return false;
        } else {
            $input.removeClass('is-invalid');
            return true;
        }
    },
});
