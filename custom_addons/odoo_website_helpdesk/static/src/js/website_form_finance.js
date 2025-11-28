/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.HelpdeskFinanceForm = publicWidget.Widget.extend({
    selector: '#Ticket_form',
    events: {
        'change #ticket_category_select': '_onCategoryChange',

        // Registration Number: Live input + final validation
        'input input[name="registration_number"]': '_onRegistrationNumberInput',
        'change input[name="registration_number"]': '_validateRegistrationNumber',

        // Bank Account
        'input input[name="bank_account"]': '_onBankAccountInput',
        'change input[name="bank_account"]': '_validateBankAccount',

        // Phone
        'input input[name="phone"]': '_onPhoneInput',
        'change input[name="phone"]': '_validatePhone',

        // AnyDesk Address
        // 'input input[name="any_desk_address"]': '_onAnyDeskAddressInput',
        // 'change input[name="any_desk_address"]': '_validateAnyDeskAddress',

        // Submit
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
        }
    },

    // === Registration Number: Live feedback ===
    _onRegistrationNumberInput: function (ev) {
        var $input = $(ev.target);
        $input.removeClass('is-invalid');
        $input.next('.custom-error-message').remove();
    },

    _validateRegistrationNumber: function () {
        var $select = this.$('#ticket_category_select');
        var selectedText = $select.find('option:selected').text().trim();
        if (selectedText !== 'Finance') {
            return true;
        }

        var $input = this.$('input[name="registration_number"]');
        var value = $input.val().trim();

        // Remove previous error
        $input.next('.custom-error-message').remove();
        $input.removeClass('is-invalid');

        if (value && !/^\d{29}$/.test(value)) {
            $input.addClass('is-invalid');
            $input.after(
                '<div class="custom-error-message text-danger small mt-1">' +
                'Registration Number must be exactly 29 digits.' +
                '</div>'
            );
            return false;
        }

        $input.removeClass('is-invalid');
        return true;
    },

    // === Bank Account ===
    _onBankAccountInput: function (ev) {
        $(ev.target).removeClass('is-invalid');
        $(ev.target).next('.custom-error-message').remove();
    },

    _validateBankAccount: function () {
        var $select = this.$('#ticket_category_select');
        var selectedText = $select.find('option:selected').text().trim();
        if (selectedText !== 'Finance') return true;

        var $input = this.$('input[name="bank_account"]');
        var value = $input.val().trim();

        $input.next('.custom-error-message').remove();
        $input.removeClass('is-invalid');

        if (value && !/^\d{13}$/.test(value)) {
            $input.addClass('is-invalid');
            $input.after(
                '<div class="custom-error-message text-danger small mt-1">Bank Account must be exactly 13 digits.</div>'
            );
            return false;
        }
        return true;
    },

    // === Phone ===
    _onPhoneInput: function (ev) {
        $(ev.target).removeClass('is-invalid');
        $(ev.target).next('.custom-error-message').remove();
    },

    _validatePhone: function () {
        var $input = this.$('input[name="phone"]');
        var value = $input.val().trim();

        $input.next('.custom-error-message').remove();
        $input.removeClass('is-invalid');

        if (value && !/^\d{10}$/.test(value)) {
            $input.addClass('is-invalid');
            $input.after(
                '<div class="custom-error-message text-danger small mt-1">Phone must be exactly 10 digits.</div>'
            );
            return false;
        }
        if (value && !value.startsWith('0')) {
            $input.addClass('is-invalid');
            $input.after(
                '<div class="custom-error-message text-danger small mt-1">Phone Number must start with 0.</div>'
            );
            return false;
        }
        return true;
    },

    // === AnyDesk Address ===
    // _onAnyDeskAddressInput: function (ev) {
    //     $(ev.target).removeClass('is-invalid');
    //     $(ev.target).next('.custom-error-message').remove();
    // },

    // _validateAnyDeskAddress: function () {
    //     var $input = this.$('input[name="any_desk_address"]');
    //     var value = $input.val().trim();

    //     $input.next('.custom-error-message').remove();
    //     $input.removeClass('is-invalid');

    //     if (value && !/^\d{10}$/.test(value)) {
    //         $input.addClass('is-invalid');
    //         $input.after(
    //             '<div class="custom-error-message text-danger small mt-1">AnyDesk Address must be exactly 10 digits.</div>'
    //         );
    //         return false;
    //     }
    //     return true;
    // },

    // === Final Submit Validation ===
    _onSubmitClick: function (ev) {
        var validRegistration = this._validateRegistrationNumber();
        var validBankAccount = this._validateBankAccount();
        var validPhone = this._validatePhone();
        // var validAnyDesk = this._validateAnyDeskAddress();

        if (!validRegistration || !validBankAccount || !validPhone /*|| !validAnyDesk*/) {
            ev.preventDefault();
            ev.stopImmediatePropagation();
            return false;
        }
    },
});