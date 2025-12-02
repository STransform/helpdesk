/** @odoo-module **/

import { Component } from "@odoo/owl";

export class Card extends Component {
    static template = "helpdesk.Card";
    static props = {
        name: String,
        value: Number,
        onClick: { type: Function, optional: true },
        color: { type: String, optional: true },
        category: { type: String, optional: true },
        iconClass: { type: String, optional: true }
    };
}