from odoo import api, fields, models

from ..lib.clothing import clothing_taxable
from .worksheet_common import LedgerReader, end_of_last_month, first_of_last_month

# Rate printed on Form ST-9, lines 7 and 9. Source:
# https://www.mass.gov/info-details/form-st-9-instructions-sales-and-use-tax-return
RATE = 0.0625

SALES_CATEGORIES = (
    "sales", "sales_clothing", "sales_exempt", "sales_exempt_materials", "sales_exempt_machinery",
)


class DurableMaSt9Worksheet(models.TransientModel):
    """Figures for the Massachusetts Sales and Use Tax return (ST-9).

    The return is filed online in MassTaxConnect. Line numbers and wording
    follow DOR's ST-9 instructions:
    https://www.mass.gov/info-details/form-st-9-instructions-sales-and-use-tax-return

    Clothing: the clothing tax's base is the whole price, but only the part
    of each article above $175 is taxable (c.64H s.6(k)). On invoices the
    part above $175 is worked out again from each line's unit price,
    discount and quantity. POS session entries group sales, so there it is
    worked back from the tax instead: clothing tax / 6.25%, which can be a
    few cents off the exact figure. The rest of the clothing sales goes on
    line 2 as nontaxable.
    """

    _name = "durable.ma.st9.worksheet"
    _description = "MA Sales and Use Tax Return Worksheet (ST-9)"

    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )
    currency_id = fields.Many2one(related="company_id.currency_id")
    date_from = fields.Date(required=True, default=first_of_last_month)
    date_to = fields.Date(required=True, default=end_of_last_month)

    line1 = fields.Monetary("1. Gross sales", compute="_compute_lines")
    line2 = fields.Monetary("2. Sales for resale, exempt sales, other adjustments", compute="_compute_lines")
    line3 = fields.Monetary("3. Exempt sales of materials, tools and fuel", compute="_compute_lines")
    line4 = fields.Monetary("4. Exempt sales of machinery and replacement parts", compute="_compute_lines")
    line5 = fields.Monetary("5. Total nontaxable sales", compute="_compute_lines")
    line6 = fields.Monetary("6. Total taxable sales", compute="_compute_lines")
    line7 = fields.Monetary("7. Total sales tax (line 6 × .0625)", compute="_compute_lines")
    line8 = fields.Monetary("8. Use tax purchases", compute="_compute_lines")
    line9 = fields.Monetary("9. Total use tax (line 8 × .0625)", compute="_compute_lines")
    line10 = fields.Monetary("10. Total sales and use tax", compute="_compute_lines")
    line11 = fields.Monetary(
        "11. Credit for prepaid sales tax on tobacco products",
        help="Tobacco retailers only. Not tracked in Odoo; enter it here.",
    )
    line12 = fields.Monetary("12. Total amount due", compute="_compute_lines")
    line13 = fields.Monetary(
        "13. Advance payment (from DOR records)",
        help="From MassTaxConnect. Not tracked in Odoo; enter it here.",
    )
    line14 = fields.Monetary("14. Amount due after payments and credits", compute="_compute_lines")
    line15 = fields.Monetary(
        "15. Advance payment penalty",
        help="Only for filers subject to the advance payment requirement. "
        "Use DOR's self-assessed advance payment penalty worksheet.",
    )
    line16 = fields.Monetary("16. Balance due with return", compute="_compute_lines")

    clothing_sales = fields.Monetary("Clothing sales (all)", compute="_compute_lines")
    clothing_taxable = fields.Monetary("Clothing over $175 per article", compute="_compute_lines")
    tax_collected = fields.Monetary(
        "Sales tax collected per the ledger", compute="_compute_lines",
        help="Sales tax posted with the MA sales taxes in the period. Tax "
        "collected from customers must be remitted even when it is more "
        "than line 7.",
    )
    difference = fields.Monetary("Collected minus line 7", compute="_compute_lines")

    @api.model
    def _pos_session_moves(self, moves):
        """The POS session entries among ``moves``. Odoo 20 posts them as
        customer invoices, with sales grouped by tax, so their lines are not
        articles. Point of Sale is not a dependency: without it, none."""
        names = [
            name for name in ("pos_session_sales_id", "pos_session_refunds_id", "pos_session_correction_id")
            if name in moves._fields
        ]
        return moves.filtered(lambda m: any(m[name] for name in names))

    def _clothing_taxable(self, ledger, taxes):
        """Part of the clothing sales above $175 per article, in company
        currency, with refunds negative."""
        if not taxes:
            return 0.0
        Line = self.env["account.move.line"]
        base_lines = Line.search(ledger.domain + [("tax_ids", "in", taxes.ids)])
        session_moves = self._pos_session_moves(base_lines.move_id)
        invoice_lines = base_lines.filtered(
            lambda l: l.move_id.move_type in ("out_invoice", "out_refund")
            and l.move_id not in session_moves
        )
        total = 0.0
        for line in invoice_lines:
            excess = float(clothing_taxable(line.price_unit, line.quantity, line.discount))
            if line.price_subtotal:
                # Into company currency, with the sign of the entry (credit +).
                excess *= -line.balance / line.price_subtotal
            elif line.move_id.move_type == "out_refund":
                excess = -excess
            total += excess
        other_moves = (base_lines - invoice_lines).move_id
        if other_moves:
            tax_lines = Line.search(ledger.domain + [
                ("tax_line_id", "in", taxes.ids), ("move_id", "in", other_moves.ids),
            ])
            total += -sum(tax_lines.mapped("balance")) / RATE
        return total

    @api.depends("company_id", "date_from", "date_to", "line11", "line13", "line15")
    def _compute_lines(self):
        for ws in self:
            cur = ws.currency_id
            ledger = LedgerReader(ws.env, ws.company_id, ws.date_from, ws.date_to)
            taxes = {cat: ledger.taxes([cat]) for cat in SALES_CATEGORIES + ("use",)}

            ws.clothing_sales = cur.round(ledger.base(taxes["sales_clothing"]))
            clothing_tax = ledger.tax(taxes["sales_clothing"])
            ws.clothing_taxable = cur.round(ws._clothing_taxable(ledger, taxes["sales_clothing"]))

            ws.line1 = cur.round(sum(ledger.base(taxes[c]) for c in SALES_CATEGORIES))
            ws.line2 = cur.round(
                ledger.base(taxes["sales_exempt"]) + ws.clothing_sales - ws.clothing_taxable
            )
            ws.line3 = cur.round(ledger.base(taxes["sales_exempt_materials"]))
            ws.line4 = cur.round(ledger.base(taxes["sales_exempt_machinery"]))
            ws.line5 = ws.line2 + ws.line3 + ws.line4
            ws.line6 = ws.line1 - ws.line5
            ws.line7 = cur.round(ws.line6 * RATE)
            ws.line8 = cur.round(ledger.base(taxes["use"], sign=1))
            ws.line9 = cur.round(ws.line8 * RATE)
            ws.line10 = ws.line7 + ws.line9
            ws.line12 = ws.line10 - ws.line11
            ws.line14 = ws.line12 - ws.line13
            ws.line16 = ws.line14 + ws.line15

            ws.tax_collected = cur.round(ledger.tax(taxes["sales"]) + clothing_tax)
            ws.difference = ws.tax_collected - ws.line7

    def action_print(self):
        self.ensure_one()
        return self.env.ref("durable_l10n_us_ma.action_report_st9").report_action(self)
