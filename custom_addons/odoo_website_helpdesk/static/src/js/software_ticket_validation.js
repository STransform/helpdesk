
import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.SoftwareTicketValidation = publicWidget.Widget.extend({
    selector: '#software_ticket_form',

    events: {
        'input input[name="phone"]': '_onPhoneInput',
        'change input[name="phone"]': '_validatePhone',
        'click button[type="submit"]': '_onSubmitClick',
    },

    _clearError($input) {
        $input.removeClass('is-invalid');
        $input.next('.invalid-feedback').remove();
    },

    _showError($input, messageKey, fallback) {
        const msg = this.$('#' + messageKey).text().trim() || fallback;
        this._clearError($input);
        $input.addClass('is-invalid');
        $input.after(`<div class="invalid-feedback d-block">${msg}</div>`);
    },

    _onPhoneInput(ev) {
        this._clearError($(ev.target));
    },

    _validatePhone() {
        const $input = this.$('input[name="phone"]');
        const val = $input.val().trim();

        if (!val) {
            this._clearError($input);
            return true;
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

    _onSubmitClick(ev) {
        if (!this._validatePhone()) {
            ev.preventDefault();
            ev.stopImmediatePropagation();
            const $firstError = this.$('.is-invalid').first();
            if ($firstError.length) {
                $('html, body').animate({ scrollTop: $firstError.offset().top - 150 }, 500);
            }
        }
    },
});