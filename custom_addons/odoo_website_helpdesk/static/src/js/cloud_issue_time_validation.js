/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";
import { _t } from "@web/core/l10n/translation";

publicWidget.registry.CloudIssueTimeValidation = publicWidget.Widget.extend({
    selector: '#cloud_ticket_form', // Target your specific form by ID

    events: {
        // When user changes the datetime-local field
        'change input[name="issue_time"]': '_onIssueTimeChange',
        'input input[name="issue_time"]': '_onIssueTimeInput',

        // Prevent form submission if invalid
        'submit': '_onFormSubmit',
    },

    // Clear error when user starts typing
    _onIssueTimeInput(ev) {
        this._clearError($(ev.currentTarget));
    },

    // Validate when field changes (picker closed or blurred)
    _onIssueTimeChange(ev) {
        this._validateIssueTime($(ev.currentTarget));
    },

    // Clear error message and styling
    _clearError($input) {
        $input.removeClass('is-invalid');
        $input.siblings('.invalid-feedback').remove();
    },

    // Show error below the input
    _showError($input, message) {
        this._clearError($input);
        $input.addClass('is-invalid');
        $input.after(`<div class="invalid-feedback d-block mt-1">${message}</div>`);
    },

    // Main validation logic
    _validateIssueTime($input) {
        const val = $input.val().trim();

        if (!val) {
            this._clearError($input);
            return true; // Optional field
        }

        // Format from <input type="datetime-local"> is YYYY-MM-DDTHH:MM (e.g., 2025-12-28T14:30)
        const selectedDate = new Date(val);

        if (isNaN(selectedDate.getTime())) {
            this._showError($input, _t("Please enter a valid date and time."));
            return false;
        }

        const now = new Date();

        if (selectedDate > now) {
            this._showError($input, _t("The time of issue occurrence cannot be set in the future."));
            return false;
        }

        this._clearError($input);
        return true;
    },

    // Final validation before submit
    _onFormSubmit(ev) {
        const $issueTimeInput = this.$('input[name="issue_time"]');

        // Only validate if the technical section is visible (since only technical has issue_time)
        if ($issueTimeInput.length && $issueTimeInput.closest('.technical-fields').hasClass('d-none')) {
            return; // Not visible → skip validation
        }

        const isValid = this._validateIssueTime($issueTimeInput);

        if (!isValid) {
            ev.preventDefault();
            ev.stopPropagation();

            // Scroll to the field
            $('html, body').animate({
                scrollTop: $issueTimeInput.offset().top - 100
            }, 500);

            // Optional: show toast or alert
            alert(_t("Please fix the error in the 'Time of Issue Occurrence' field."));
        }
    },
});