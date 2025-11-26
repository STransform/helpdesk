/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.HelpdeskFinanceForm = publicWidget.Widget.extend({
    selector: '#Ticket_form',
    events: {
        'change #ticket_category_select': '_onCategoryChange',
        'input input[name="registration_number"]': '_onRegistrationNumberInput',
        'change input[name="registration_number"]': '_validateRegistrationNumber',
        'input input[name="phone"]': '_onPhoneInput',
        'change input[name="phone"]': '_validatePhone',
        'click .s_website_form_send': '_onSubmitClick',
    },

    start: function () {
        this._onCategoryChange();
        return this._super.apply(this, arguments);
    },

    _onCategoryChange: function () {
        var $select = this.$('#ticket_category_select');
        var selectedText = $select.find('option:selected').text().trim();
        var $financeFields = this.$('.finance-field');

        if (selectedText === 'Finance') {
            $financeFields.removeClass('d-none');
            $financeFields.find('input').prop('required', true);
        } else {
            $financeFields.addClass('d-none');
            $financeFields.find('input').prop('required', false).val('');
            // Clear validation errors
            $financeFields.find('input').removeClass('is-invalid');
            $financeFields.find('.custom-error-message').remove();
        }
    },

    _onSubmitClick: function (ev) {
        var validRegistration = this._validateRegistrationNumber();
        var validPhone = this._validatePhone();

        if (!validRegistration || !validPhone) {
            ev.preventDefault();
            ev.stopImmediatePropagation();
            return false;
        }
    },

    _onRegistrationNumberInput: function (ev) {
        $(ev.target).removeClass('is-invalid');
        $(ev.target).next('.custom-error-message').remove();
    },

    _validateRegistrationNumber: function () {
        var $select = this.$('#ticket_category_select');
        var selectedText = $select.find('option:selected').text().trim();
        if (selectedText !== 'Finance') {
            return true;
        }

        var $input = this.$('input[name="registration_number"]');
        var value = $input.val();

        // Remove existing error
        $input.next('.custom-error-message').remove();

        if (value && !/^\d{29}$/.test(value)) {
            $input.addClass('is-invalid');
            $input.after('<div class="custom-error-message text-danger small mt-1">Registration Number must be exactly 29 digits.</div>');
            return false;
        } else {
            $input.removeClass('is-invalid');
            return true;
        }
    },

    _onPhoneInput: function (ev) {
        $(ev.target).removeClass('is-invalid');
        $(ev.target).next('.custom-error-message').remove();
    },

    _validatePhone: function () {
        var $input = this.$('input[name="phone"]');
        var value = $input.val();

        // Remove existing error
        $input.next('.custom-error-message').remove();

        if (value && !/^0\d{9}$/.test(value)) {
            $input.addClass('is-invalid');
            $input.after('<div class="custom-error-message text-danger small mt-1">Phone Number must be exactly 10 digits and start with 0.</div>');
            return false;
        } else {
            $input.removeClass('is-invalid');
            return true;
        }
    },
});
