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
    var $cloudFields = this.$('.cloud-field');
    var $companyField = this.$('.company-field');  // Single company field

    // Reset all
    $nidFields.addClass('d-none');
    $nidFields.find('input, select').prop('required', false);
    $softwareFields.addClass('d-none');
    $softwareFields.find('input, select').prop('required', false);
    $cloudFields.addClass('d-none');
    $cloudFields.find('input, select').prop('required', false);
    $companyField.addClass('d-none');
    $companyField.find('input').prop('required', false);

    if (supportType === 'nid') {
        $nidFields.removeClass('d-none');
        this.$('select[name="location_id"]').prop('required', true);
    } 
    else if (supportType === 'software') {
        $softwareFields.removeClass('d-none');
        $companyField.removeClass('d-none');
        this.$('select[name="project_type"]').prop('required', true);
        this.$('input[name="company_name"]').prop('required', true);
    }
    else if (supportType === 'cloud') {
        $cloudFields.removeClass('d-none');
        $companyField.removeClass('d-none');  // Show the same field for Cloud
        this.$('input[name="company_name"]').prop('required', true);
    }
},
});
