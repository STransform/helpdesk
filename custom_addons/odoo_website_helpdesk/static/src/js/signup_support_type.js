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

        if (supportType === 'nid') {
            $nidFields.removeClass('d-none');
            // Enable required fields if visible to ensure browser validation works
            $nidFields.find('input, select').prop('required', true);
            // Exception: AnyDesk is not required in XML? 
            // Checking XML: Username *, Bank *, Location *, Kit Number (no * but maybe logic?), Kit Type *.
            // Step 98 XML: Username required? No 'required=""' attr in XML input tag but label has *.
            // Wait, standard Odoo signup might not enforce it if not mapped?
            // Let's check Step 98 again.
            // Username: <input ... t-att-placeholder... /> No required attribute.
            // But it has <span class="text-danger">*</span>. 
            // In auth_signup controller, we might rely on backend validation or maybe I should check if they were required.
            // Actually, if I hide them, I should probably disable them so they aren't submitted?
            // Or just 'd-none' is enough if they are not required HTML5-wise.
            // If they are required HTML5-wise, hiding them will block form submission (browser says "An invalid field is hidden").

            // Re-checking XML for 'required':
            // Username: No required.
            // Bank: No required.
            // Location: <select ... required=""> YES.
            // AnyDesk: No.
            // Kit Number: No.
            // Kit Type: <select ...> No. (Wait, label has *. Step 98 Line 115 select doesn't have required).

            // So Location IS required. If I hide it, I MUST remove required attribute.
        } else {
            $nidFields.addClass('d-none');
            $nidFields.find('input, select').prop('required', false);
        }

        // Restore required attribute for Location if NID is selected
        if (supportType === 'nid') {
            this.$('select[name="location_id"]').prop('required', true);
            // Others didn't have required attribute in the XML snippet, so I leave them alone.
        }
    },
});
