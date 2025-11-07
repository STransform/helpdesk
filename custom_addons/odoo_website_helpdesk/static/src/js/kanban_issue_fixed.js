odoo.define('odoo_website_helpdesk.kanban_issue_fixed', function (require) {
    "use strict";

    const KanbanRecord = require('web.KanbanRecord');

    KanbanRecord.include({
        events: _.defaults({
            'click .o_issue_fixed_toggle': '_onIssueFixedClick',
            'change .o_issue_fixed_checkbox': '_onIssueFixedChange',
        }, KanbanRecord.prototype.events),

        _onIssueFixedClick: function (ev) {
            ev.stopPropagation();
            const $checkbox = this.$('.o_issue_fixed_checkbox');
            $checkbox.prop('checked', !$checkbox.prop('checked')).trigger('change');
        },

        _onIssueFixedChange: function (ev) {
            ev.stopPropagation();
            const $checkbox = $(ev.currentTarget);
            const recordId = parseInt($checkbox.attr('id').replace('issue_fixed_', ''), 10);
            const newValue = $checkbox.is(':checked') ? 'yes' : 'no';

            this._rpc({
                model: 'ticket.helpdesk',
                method: 'write',
                args: [[recordId], { issue_fixed: newValue }],
            }).then(() => {
                // Success
            }).guardedCatch((err) => {
                $checkbox.prop('checked', newValue === 'yes' ? false : true);
                this.displayNotification({
                    title: 'Error',
                    message: err.message?.data?.message || 'Update failed.',
                    type: 'danger',
                });
            });
        },
    });
});