/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.LogisticSupportForm = publicWidget.Widget.extend({
    selector: '#Supervisor_Ticket_form',
    events: {
        'change select[name="logistics_category"]': '_onCategoryChange',
        'input input[name="quantity"]': '_onQuantityInput',
        'change input[name="quantity"]': '_validateQuantity',
        'input input[name="logistic_phone"]': '_onLogisticPhoneInput',
        'change input[name="logistic_phone"]': '_validateLogisticPhone',
        'input input[name="transportation_date"]': '_onTransportationDateInput',
        'change input[name="transportation_date"]': '_validateTransportationDate',
        'click .s_website_form_send': '_onSubmitClick',
    },

    start: function () {
        this._onCategoryChange();
        this._validateTransportationDate();
        this._validateQuantity();
        this._validateLogisticPhone();  // Initial validation
        return this._super.apply(this, arguments);
    },

    _onCategoryChange: function () {
        var category = this.$('select[name="logistics_category"]').val();

        this.$('#field_consent_form_type, #field_device_name, #field_officer_name, ' +
            '#field_location_to, #field_transportation_date, #field_kit_type, #field_kit_number')
            .addClass('d-none');

        if (category === 'consent_form_type') {
            this.$('#field_consent_form_type').removeClass('d-none');
        } else if (category === 'failed_device') {
            this.$('#field_device_name, #field_officer_name, #field_kit_type, #field_kit_number')
                .removeClass('d-none');
        } else if (category === 'kit_transportation') {
            this.$('#field_location_to, #field_transportation_date, #field_kit_type, #field_kit_number')
                .removeClass('d-none');
        }

        // Re-trigger validations
        this._validateQuantity();
        this._validateTransportationDate();
        this._validateLogisticPhone();
    },

    // === Logistic Phone Validation (Same as regular phone) ===
    _onLogisticPhoneInput: function (ev) {
        const $input = $(ev.target);
        $input.removeClass('is-invalid');
        $input.nextAll('.custom-error-message').remove();
    },

    _validateLogisticPhone: function () {
        var $input = this.$('input[name="logistic_phone"]');
        var value = $input.val().trim();

        // Clean previous errors
        $input.removeClass('is-invalid');
        $input.nextAll('.custom-error-message').remove();

        // Skip if empty (optional field)
        if (!value) {
            return true;
        }

        // Must be exactly 10 digits
        if (!/^\d{10}$/.test(value)) {
            $input.addClass('is-invalid');
            var msg = $('#err_msg_phone', '#finance_error_messages').text().trim()
                || $('#err_msg_phone', '#logistic_error_messages').text().trim()
                || 'Phone Number must be exactly 10 digits.';
            $input.after('<div class="custom-error-message text-danger small mt-1">' + msg + '</div>');
            return false;
        }

        // Must start with 0
        if (!value.startsWith('0')) {
            $input.addClass('is-invalid');
            var msg = $('#err_msg_phone_start', '#finance_error_messages').text().trim()
                || $('#err_msg_phone_start', '#logistic_error_messages').text().trim()
                || 'Phone Number must start with 0.';
            $input.after('<div class="custom-error-message text-danger small mt-1">' + msg + '</div>');
            return false;
        }

        return true;
    },

    _onTransportationDateInput: function (ev) {
        const $input = $(ev.target);
        $input.removeClass('is-invalid');
        $input.nextAll('.custom-error-message').remove();
    },

    _validateTransportationDate: function () {
        var $input = this.$('input[name="transportation_date"]');
        var selectedDate = $input.val();

        $input.removeClass('is-invalid');
        $input.nextAll('.custom-error-message').remove();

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
            $input.after('<div class="custom-error-message text-danger small mt-1">' + msg + '</div>');
            return false;
        }

        return true;
    },

    _onQuantityInput: function (ev) {
        const $input = $(ev.target);
        $input.removeClass('is-invalid');
        $input.nextAll('.custom-error-message').remove();
    },

    _validateQuantity: function () {
        var $input = this.$('input[name="quantity"]');
        var value = $input.val().trim();

        $input.removeClass('is-invalid');
        $input.nextAll('.custom-error-message').remove();

        if (!$input.is(':visible') || value === '') {
            return true;
        }

        var num = parseFloat(value);
        if (isNaN(num) || num <= 0 || !Number.isInteger(num)) {
            $input.addClass('is-invalid');
            var msg = this.$('#err_msg_quantity').text().trim() || 'Quantity must be a positive integer greater than zero.';
            $input.after('<div class="custom-error-message text-danger small mt-1">' + msg + '</div>');
            return false;
        }

        return true;
    },

    _onSubmitClick: function (ev) {
        const validations = [
            this._validateQuantity(),
            this._validateTransportationDate(),
            this._validateLogisticPhone()  // Now included!
        ];

        if (validations.includes(false)) {
            ev.preventDefault();
            ev.stopImmediatePropagation();
            this.$('.is-invalid').first().closest('.form-field').get(0)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
            return false;
        }
    },
});