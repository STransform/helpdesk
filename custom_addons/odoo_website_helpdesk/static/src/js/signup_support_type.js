/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.SignupSupportType = publicWidget.Widget.extend({
    selector: 'form[action="/web/signup"]',
    events: {
        'change select[name="support_type"]': '_onSupportTypeChange',
    },

    start: function () {
        this._onSupportTypeChange();
        return this._super.apply(this, arguments);
    },

    _onSupportTypeChange: function () {
        var supportType = this.$('select[name="support_type"]').val();
        var $nidFields = this.$('.nid-field');
        var $softwareFields = this.$('.software-field');

        // Reset all first
        $nidFields.addClass('d-none');
        $nidFields.find('input, select').prop('required', false);
        $softwareFields.addClass('d-none');
        $softwareFields.find('input, select').prop('required', false);

        if (supportType === 'nid') {
            $nidFields.removeClass('d-none');
            // Restore required attribute for Location
            this.$('select[name="location_id"]').prop('required', true);
        } else if (supportType === 'software') {
            $softwareFields.removeClass('d-none');
            // Make Software fields required if needed
            this.$('select[name="project_type"]').prop('required', true);
            this.$('input[name="company_name"]').prop('required', true);
        }
    },
});
