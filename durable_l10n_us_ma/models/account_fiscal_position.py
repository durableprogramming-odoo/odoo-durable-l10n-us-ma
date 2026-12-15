from odoo import fields, models


class AccountFiscalPosition(models.Model):
    _inherit = "account.fiscal.position"

    durable_ma_municipality_id = fields.Many2one(
        "durable.ma.municipality",
        string="MA Selling Location",
        readonly=True,
        help="Set by the Massachusetts location wizard. Orders and invoices "
        "with this fiscal position are reported under this town.",
    )
