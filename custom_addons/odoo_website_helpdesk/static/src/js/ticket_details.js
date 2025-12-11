/** @odoo-module **/
import { _t } from "@web/core/l10n/translation";

//enables a popover on elements with the ID 'popover' when a mouseover event occurs.
$(document).on("mouseover", "#popover", function (event) {
  var self = this;
  var item_text = "";
  if (self.parentElement.parentElement.children[3]) {
    item_text =
      _t("Ticket : ") +
      self.parentElement.parentElement.children[1].outerText +
      "<br/>" +
      _t("Subject : ") +
      self.parentElement.parentElement.children[2].outerText +
      "<br/>" +
      _t("Cost : ") +
      self.parentElement.parentElement.children[4].outerText +
      "<br/>" +
      _t("Priority : ") +
      self.parentElement.parentElement.children[6].outerText +
      "<br/>" + "<br/>" +
      _t("Description : ") +
      self.parentElement.parentElement.children[3].outerText +
      "<br/>";
  }
  $(this).popover({
    html: true,
    placement: "right",
    trigger: "hover",
    title: _t("Ticket Details"),
    content: "<span>" + item_text + "</span>",
  });
});
