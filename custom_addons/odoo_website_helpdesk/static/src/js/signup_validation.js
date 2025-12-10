/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.SignupFormValidation = publicWidget.Widget.extend({
    selector: 'form[action="/web/signup"]',

    events: {
        // Phone number
        'input input[name="phone"]': '_onPhoneInput',
        'change input[name="phone"]': '_validatePhone',

        // Bank Account
        'input input[name="bank_account"]': '_onBankAccountInput',
        'change input[name="bank_account"]': '_validateBankAccount',

        // Password match
        'input input[name="password"], input[name="confirm_password"]': '_onPasswordInput',
        'change input[name="confirm_password"]': '_validatePasswordMatch',

        // Prevent submit if invalid
        'click button[type="submit"]': '_onSubmit',
    },

    // Clear error on typing
    _clearError($input) {
        $input.removeClass('is-invalid');
        $input.next('.invalid-feedback').remove();
    },

    // Show error
    _showError($input, message) {
        this._clearError($input);
        $input.addClass('is-invalid');
        $input.after(`<div class="invalid-feedback d-block">${message}</div>`);
    },

    // Phone
    _onPhoneInput(ev) {
        this._clearError($(ev.target));
    },
    _validatePhone() {
        const $input = this.$('input[name="phone"]');
        const val = $input.val().trim();

        if (!val) return true; // optional field

        if (!/^\d{10}$/.test(val)) {
            const msg = $('#err_phone_digits').text().trim() || 'Phone must be exactly 10 digits';
            this._showError($input, msg);
            return false;
        }
        if (!val.startsWith('0')) {
            const msg = $('#err_phone_start').text().trim() || 'Phone must start with 0';
            this._showError($input, msg);
            return false;
        }
        this._clearError($input);
        return true;
    },

    // Bank Account
    _onBankAccountInput(ev) {
        this._clearError($(ev.target));
    },
    _validateBankAccount() {
        const $input = this.$('input[name="bank_account"]');
        const val = $input.val().trim();

        if (!val) return true; // optional

        if (!/^\d{13}$/.test(val)) {
            const msg = $('#err_bank_digits').text().trim() || 'Bank account must be exactly 13 digits';
            this._showError($input, msg);
            return false;
        }
        this._clearError($input);
        return true;
    },

    // Password Match
    _onPasswordInput() {
        // Clear confirm password error when user types in either field
        this.$('input[name="confirm_password"]').removeClass('is-invalid')
            .next('.invalid-feedback').remove();
    },
    _validatePasswordMatch() {
        const $pass = this.$('input[name="password"]');
        const $confirm = this.$('input[name="confirm_password"]');
        const pass = $pass.val();
        const confirm = $confirm.val();

        if (confirm && pass !== confirm) {
            const msg = $('#err_password_mismatch').text().trim() || 'Passwords do not match';
            this._showError($confirm, msg);
            return false;
        }
        this._clearError($confirm);
        return true;
    },

    // Final submit validation
    _onSubmit(ev) {
        const validPhone = this._validatePhone();
        const validBank = this._validateBankAccount();
        const validPassMatch = this._validatePasswordMatch();

        if (!validPhone || !validBank || !validPassMatch) {
            ev.preventDefault();
            ev.stopPropagation();
        }
    },
});