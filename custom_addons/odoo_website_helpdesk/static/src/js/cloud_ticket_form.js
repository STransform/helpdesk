/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.CloudTicketForm = publicWidget.Widget.extend({
    selector: '#cloud_ticket_form',

    events: {
        'change select[name="issue_type"]': '_onIssueTypeChange',
    },

    start: function () {
        this.$issueType = this.$('select[name="issue_type"]');
        this.$mainDesc = this.$('.description-field');
        this.$financialDesc = this.$('.financial-description');
        this.$managementDesc = this.$('.management-description');
        this.$technicalSection = this.$('.technical-fields');
        this.$financialSection = this.$('.financial-fields');
        this.$managementSection = this.$('.management-fields');

        this._onIssueTypeChange();

        return this._super.apply(this, arguments);
    },

    _onIssueTypeChange: function () {
        const selected = this.$issueType.val();

        // Hide everything conditional first
        this.$technicalSection.addClass('d-none');
        this.$financialSection.addClass('d-none');
        this.$managementSection.addClass('d-none');
        this.$mainDesc.addClass('d-none');
        this.$financialDesc.addClass('d-none');
        this.$managementDesc.addClass('d-none');

        // Reset required flags
        this.$('textarea[name="description"], textarea[name="billing_description"], textarea[name="management_reason"]')
            .prop('required', false);

        if (!selected) {
            this.$mainDesc.removeClass('d-none');
            this.$('textarea[name="description"]').prop('required', true);
            return;
        }

        if (selected === 'technical') {
            this.$technicalSection.removeClass('d-none');
            this.$mainDesc.removeClass('d-none');
            this.$('textarea[name="description"]').prop('required', true);
        }
        else if (selected === 'financial') {
            this.$financialSection.removeClass('d-none');
            this.$financialDesc.removeClass('d-none');
            this.$('textarea[name="billing_description"]').prop('required', true);
        }
        else if (selected === 'management') {
            this.$managementSection.removeClass('d-none');
            this.$managementDesc.removeClass('d-none');
            this.$('textarea[name="management_reason"]').prop('required', true);
        }

        // Clear hidden inputs
        this.$('.d-none').find('input, select, textarea')
            .not('[type="file"]')
            .val('');
    },
});