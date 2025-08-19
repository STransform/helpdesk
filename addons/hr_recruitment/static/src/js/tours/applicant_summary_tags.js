odoo.define('hr_recruitment.applicant_summary_tags', function (require) {
    "use strict";

    var FormController = require('web.FormController');

    FormController.include({
        _onOpenRecord: function (event) {
            var self = this;
            if (this.modelName === 'hr.applicant.summary' && event.data.fieldName === 'applicant_ids') {
                event.stopPropagation();
                var applicantId = event.data.id;
                console.log("Opening ApplicantDetailsWizard for applicant_id:", applicantId);
                if (!applicantId) {
                    console.error("No applicant_id provided in _onOpenRecord");
                    return;
                }
                this.do_action({
                    type: 'ir.actions.act_window',
                    res_model: 'hr.applicant.details.wizard',
                    view_mode: 'form',
                    views: [[false, 'form']],
                    target: 'new',
                    context: {
                        'default_applicant_id': applicantId,
                        'active_id': applicantId,
                        'active_model': 'hr.applicant',
                    },
                }, {
                    on_close: function () {
                        self.trigger_up('reload');
                    }
                });
            } else {
                this._super.apply(this, arguments);
            }
        },
    });
});