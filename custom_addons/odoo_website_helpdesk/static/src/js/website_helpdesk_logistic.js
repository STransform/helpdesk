/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.LogisticSupportForm = publicWidget.Widget.extend({
    selector: '#Supervisor_Ticket_form',
    events: {
        'change select[name="logistics_category"]': '_onCategoryChange',
        'input input[name="quantity"]': '_onQuantityInput',
        'change input[name="quantity"]': '_validateQuantity',
        'input input[name="transportation_date"]': '_onTransportationDateInput',
        'change input[name="transportation_date"]': '_validateTransportationDate',  // Add validation on change/blur
        'click .s_website_form_send': '_onSubmitClick',
    },

    start: function () {
        this._onCategoryChange();  // Initialize visibility
        this._validateTransportationDate();  // Initial validation state
        this._validateQuantity();
        return this._super.apply(this, arguments);
    },

    _onCategoryChange: function () {
        var category = this.$('select[name="logistics_category"]').val();

        // Hide all conditional fields
        this.$('#field_consent_form_type, #field_device_name, #field_officer_name, ' +
            '#field_location_to, #field_transportation_date, #field_kit_type, #field_kit_number')
            .addClass('d-none');

        // Show relevant fields
        if (category === 'consent_form_type') {
            this.$('#field_consent_form_type').removeClass('d-none');
        } else if (category === 'failed_device') {
            this.$('#field_device_name, #field_officer_name, #field_kit_type, #field_kit_number')
                .removeClass('d-none');
        } else if (category === 'kit_transportation') {
            this.$('#field_location_to, #field_transportation_date, #field_kit_type, #field_kit_number')
                .removeClass('d-none');
        }

        // Re-validate fields when category changes (in case hidden/visible fields affect validity)
        this._validateQuantity();
        this._validateTransportationDate();
    },

    _onSubmitClick: function (ev) {
        // Run all custom validations
        var isQuantityValid = this._validateQuantity();
        var isDateValid = this._validateTransportationDate();

        if (!isQuantityValid || !isDateValid) {
            ev.preventDefault();
            ev.stopImmediatePropagation();
            // Optional: scroll to first error
            this.$('.is-invalid').first().closest('.form-field').get(0)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
            return false;
        }
    },

    _onTransportationDateInput: function (ev) {
        const $input = $(ev.target);
        $input.removeClass('is-invalid');
        $input.next('.custom-error-message').remove();
    },

    _validateTransportationDate: function () {
        var $input = this.$('input[name="transportation_date"]');
        var selectedDate = $input.val();

        // Clean previous error
        $input.removeClass('is-invalid');
        $input.next('.custom-error-message').remove();

        // Only validate if field is visible and has a value
        if (!$input.is(':visible') || !selectedDate) {
            return true;
        }

        var today = new Date();
        today.setHours(0, 0, 0, 0);

        var chosen = new Date(selectedDate);
        if (isNaN(chosen.getTime())) {
            $input.addClass('is-invalid');
            var msg = this.$('#err_msg_date_format').text().trim() || 'Invalid date format.';
            $input.after('<div class="custom-error-message text-danger small mt-1">' + msg + '</div>');
            return false;
        }

        chosen.setHours(0, 0, 0, 0);

        if (chosen < today) {
            $input.addClass('is-invalid');
            var msg = this.$('#err_msg_date').text().trim() || 'Transportation Date cannot be in the past.';
            $input.after(
                '<div class="custom-error-message text-danger small mt-1">' +
                msg +
                '</div>'
            );
            return false;
        }

        return true;
    },

    _onQuantityInput: function (ev) {
        const $input = $(ev.target);
        $input.removeClass('is-invalid');
        $input.next('.custom-error-message').remove();
    },

    _validateQuantity: function () {
        var $input = this.$('input[name="quantity"]');
        var value = $input.val().trim();

        // Clean previous error
        $input.removeClass('is-invalid');
        $input.next('.custom-error-message').remove();

        // Only validate if field is visible
        if (!$input.is(':visible')) {
            return true;
        }

        // Allow empty (optional field), or must be positive number
        if (value === '') {
            return true; // or return false if quantity is required when visible
        }

        var num = parseFloat(value);

        if (isNaN(num) || num <= 0 || !Number.isInteger(num)) {
            $input.addClass('is-invalid');
            var msg = this.$('#err_msg_quantity').text().trim() || 'Quantity must be a positive integer greater than zero.';
            $input.after(
                '<div class="custom-error-message text-danger small mt-1">' +
                msg +
                '</div>'
            );
            return false;
        }

        return true;
    },
});