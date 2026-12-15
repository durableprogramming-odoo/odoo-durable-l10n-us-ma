from odoo import fields, models

# Where a tax's sales go on the Massachusetts returns.
MA_CATEGORIES = [
    ("sales", "Sales tax (ST-9)"),
    ("sales_clothing", "Sales tax, clothing over $175 (ST-9)"),
    ("sales_exempt", "Resale, exempt buyer or nontaxable (ST-9 line 2)"),
    ("sales_exempt_materials", "Exempt materials, tools, fuel (ST-9 line 3)"),
    ("sales_exempt_machinery", "Exempt machinery, parts (ST-9 line 4)"),
    ("use", "Use tax (ST-9 line 8)"),
    ("meals_state", "Meals, state 6.25%"),
    ("meals_local", "Meals, local option"),
    ("meals_exempt", "Meals, exempt"),
    ("rooms_state", "Rooms, state 5.7%"),
    ("rooms_local", "Rooms, local option"),
    ("rooms_convention", "Rooms, convention center fee"),
    ("rooms_cape", "Rooms, Cape Cod and Islands fund"),
    ("rooms_impact", "Rooms, short-term rental impact fee"),
]


class AccountTax(models.Model):
    _inherit = "account.tax"

    durable_ma_tax_category = fields.Selection(
        MA_CATEGORIES,
        string="MA Return Category",
        help="Where this tax's sales go on the Massachusetts return "
        "worksheets (ST-9, meals).",
    )
    durable_ma_municipality_id = fields.Many2one(
        "durable.ma.municipality",
        string="MA Town",
        help="For local taxes, and for per-location copies of the state "
        "meals and rooms taxes: the town the sale is reported under.",
    )
