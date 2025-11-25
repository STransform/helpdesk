/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.LogisticSupportForm = publicWidget.Widget.extend({
    selector: '#Supervisor_Ticket_form',
    events: {
        'change select[name="logistics_category"]': '_onCategoryChange',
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
});
