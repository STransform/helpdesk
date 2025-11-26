/** @odoo-module **/

import publicWidget from "@web/legacy/js/public/public_widget";

publicWidget.registry.HelpdeskFinanceForm = publicWidget.Widget.extend({
    selector: '#Ticket_form',
    events: {
        'change #ticket_category_select': '_onCategoryChange',
    },

    start: function () {
        this._onCategoryChange();
        return this._super.apply(this, arguments);
    },

    _onCategoryChange: function () {
        var $select = this.$('#ticket_category_select');
        var selectedText = $select.find('option:selected').text().trim();
        var $financeFields = this.$('.finance-field');

        if (selectedText === 'Finance') {
            $financeFields.removeClass('d-none');
            $financeFields.find('input').prop('required', true);
        } else {
            $financeFields.addClass('d-none');
            $financeFields.find('input').prop('required', false).val('');
        }
    },
});
