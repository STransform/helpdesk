/** @odoo-module **/

import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

export class IframeField extends Component {
    static template = "odoo_apache_superset.IframeField";
    static props = {
        ...standardFieldProps,
    };

    setup() {
        super.setup();
        // For convenience, store the iframe URL
        const id = this.props.record.data.dashboard_id;
        this.iframeUrl = id ? `/superset/dashboard/p/${id}` : "";
    }
}

// ✅ Wrap in an object with `component` key
export const iframeField = {
    component: IframeField,
}

// ✅ Register field
registry.category("fields").add("iframe_field", iframeField);
