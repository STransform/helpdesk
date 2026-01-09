/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.CloudTicketValidation = publicWidget.Widget.extend({
    selector: '#cloud_ticket_form',

    events: {
        // Phone
        'input input[name="phone"]': '_onPhoneInput',
        'change input[name="phone"]': '_validatePhone',

        // Time of Issue (Technical only)
        'input input[name="issue_time"]': '_onIssueTimeInput',
        'change input[name="issue_time"]': '_validateIssueTime',

        // Prevent submit if invalid
        'click button[type="submit"]': '_onSubmitClick',
    },

    // Clear error styling and message
    _clearError($input) {
        $input.removeClass('is-invalid');
        $input.next('.invalid-feedback').remove();
    },

    // Show localized error
    _showError($input, messageKey, fallback) {
        const msg = this.$('#' + messageKey).text().trim() || fallback;
        this._clearError($input);
        $input.addClass('is-invalid');
        $input.after(`<div class="invalid-feedback d-block">${msg}</div>`);
    },

    // === Phone Validation ===
    _onPhoneInput(ev) {
        this._clearError($(ev.target));
    },

    _validatePhone() {
        const $input = this.$('input[name="phone"]');
        const val = $input.val().trim();

        if (!val) {
            this._clearError($input);
            return true; // Optional field
        }

        if (!/^\d{10}$/.test(val)) {
            this._showError($input, 'err_phone_digits', 'Phone must be exactly 10 digits');
            return false;
        }
        if (!val.startsWith('0')) {
            this._showError($input, 'err_phone_start', 'Phone must start with 0');
            return false;
        }

        this._clearError($input);
        return true;
    },

    // === Issue Time Validation (cannot be future) ===
    _onIssueTimeInput(ev) {
        this._clearError($(ev.target));
    },

    _validateIssueTime() {
        const $input = this.$('input[name="issue_time"]');
        const val = $input.val().trim();

        // Only validate if field is visible (technical issue selected)
        if ($input.closest('.technical-fields').hasClass('d-none')) {
            this._clearError($input);
            return true;
        }

        if (!val) {
            this._clearError($input);
            return true; // Optional
        }

        // datetime-local format: YYYY-MM-DDTHH:MM
        const selected = new Date(val);
        const now = new Date();

        if (isNaN(selected.getTime())) {
            this._showError($input, 'err_invalid_time', 'Please enter a valid date and time.');
            return false;
        }

        if (selected > now) {
            this._showError($input, 'err_future_time', 'The time of issue occurrence cannot be set in the future.');
            return false;
        }

        this._clearError($input);
        return true;
    },

    // === Final Submit Validation ===
    _onSubmitClick(ev) {
        const validPhone = this._validatePhone();
        const validTime = this._validateIssueTime();

        if (!validPhone || !validTime) {
            ev.preventDefault();
            ev.stopImmediatePropagation();

            // Optional: Scroll to first error
            const $firstError = this.$('.is-invalid').first();
            if ($firstError.length) {
                $('html, body').animate({
                    scrollTop: $firstError.offset().top - 150
                }, 500);
            }
        }
    },
});