from odoo import models, fields, api, exceptions

class SupersetDashboard(models.Model):
    _name = "superset.dashboard"
    _description = "Superset Dashboard"

    name = fields.Char("Name", required=True)
    dashboard_id = fields.Char("Dashboard ID", required=True)
    menu_id = fields.Many2one("ir.ui.menu", string="Menu Item", readonly=True)
    action_id = fields.Many2one("ir.actions.act_window", string="Action", readonly=True)
    

    @api.model
    def create(self, vals):
        record = super().create(vals)
        record._create_menu_action()
        return record

    def write(self, vals):
        res = super().write(vals)
        for rec in self:
            rec._update_menu_action()
        return res

    def unlink(self):
        for rec in self:
            rec._delete_menu_action()
        return super().unlink()

    def _create_menu_action(self):
        for rec in self:
            action = self.env["ir.actions.act_window"].create({
                "name": rec.name,
                "res_model": "superset.dashboard",
                "view_mode": "form",
                "res_id": rec.id,
                "target": "current",
                'view_id': self.env.ref('odoo_apache_superset.view_superset_dashboard_form_embedded').id,
                "context": {
                    "dashboard_id": rec.dashboard_id,
                }
            })
            try:
                root_menu = self.env.ref("odoo_apache_superset.menu_superset_root")
            except Exception:
                root_menu = None
            parent_id = root_menu.id if root_menu else False
            menu = self.env["ir.ui.menu"].create({
                "name": rec.name,
                "parent_id": parent_id,
                "action": f"ir.actions.act_window,{action.id}",
            })
            rec.action_id = action.id
            rec.menu_id = menu.id

    def _update_menu_action(self):
        for rec in self:
            if rec.action_id:
                rec.action_id.sudo().write({
                    "name": rec.name,
                    "res_id": rec.id,
                })
            if rec.menu_id:
                rec.menu_id.sudo().write({
                    "name": rec.name,
                })

    def _delete_menu_action(self):
        for rec in self:
            if rec.menu_id:
                try:
                    rec.menu_id.sudo().unlink()
                except Exception:
                    pass
            if rec.action_id:
                try:
                    rec.action_id.sudo().unlink()
                except Exception:
                    pass
