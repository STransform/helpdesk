/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.SignupSupportType = publicWidget.Widget.extend({
    selector: 'form[action="/web/signup"]',
    events: {
        'change select[name="support_type"]': '_onSupportTypeChange',
    },

    start: function () {
        // Run once on page load
        this._onSupportTypeChange();
        return this._super.apply(this, arguments);
    },

    _onSupportTypeChange: function () {
        const supportType = this.$('select[name="support_type"]').val();

        // Get all field groups
        const $nidFields       = this.$('.nid-field');
        const $softwareFields  = this.$('.software-field');
        const $cloudFields     = this.$('.cloud-field');
        const $companyField    = this.$('.company-field');

        // Hide everything first
        $nidFields.addClass('d-none');
        $softwareFields.addClass('d-none');
        $cloudFields.addClass('d-none');
        $companyField.addClass('d-none');

        // Reset required flags
        this.$('input, select', '.nid-field, .software-field, .cloud-field, .company-field')
            .prop('required', false);

        // Now show based on selection
        if (supportType === 'nid') {
            $nidFields.removeClass('d-none');
            // Required NID fields
            this.$('select[name="location_id"]').prop('required', true);
            this.$('input[name="username"]').prop('required', true);
            this.$('select[name="kit_type_id"]').prop('required', true);
        }
        else if (supportType === 'software') {
            $companyField.removeClass('d-none');
            $softwareFields.removeClass('d-none');

            this.$('input[name="company_name"]').prop('required', true);
            this.$('input[name="project_module_names"]').prop('required', true);
        }
        else if (supportType === 'cloud') {
            $companyField.removeClass('d-none');
            $cloudFields.removeClass('d-none');

            this.$('input[name="company_name"]').prop('required', true);
            this.$('input[name="tenant_id"]').prop('required', true);
        }
    },
});