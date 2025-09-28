/** @odoo-module **/
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { Component } from "@odoo/owl";

class QualityResultField extends Component {
  static template = "store.QualityResultField";
  static props = {
    ...standardFieldProps,
  };

  /** Input handler writing back unified value */
  onInput(ev) {
    if (!this.props.record || this.props.readonly) return;
    const record = this.props.record;
    const checkType = record.data.check_type;
    let newVal = ev.target.value;
    switch (checkType) {
      case "numeric":
        if (newVal === "") newVal = false;
        break;
      case "boolean":
        if (newVal === "" || (newVal !== "pass" && newVal !== "fail"))
          newVal = false;
        break;
      case "text":
        if (newVal === "") newVal = false;
        break;
      default:
        newVal = false;
    }
    record.update({ [this.props.name]: newVal });
  }

  /** Handle boolean checkbox toggle */
  onBooleanToggle(ev) {
    if (!this.props.record || this.props.readonly) return;
    const record = this.props.record;
    const value = ev.target.value;
    const isChecked = ev.target.checked;
    let newVal = false;
    if (isChecked) {
      newVal = value; // 'pass' or 'fail'
    }
    // If unchecking, clear the value
    record.update({ [this.props.name]: newVal });
  }

  get isQuickEditable() {
    const type = this.props.record?.data?.check_type;
    if (type === "boolean" || type === "numeric") {
      return false;
    }
    return !this.props.readonly;
  }
}

registry
  .category("fields")
  .add("quality_result", { component: QualityResultField });

export default QualityResultField;
