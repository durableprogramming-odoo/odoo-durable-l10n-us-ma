from odoo import api, fields, models
from odoo.fields import Command

from .worksheet_common import LedgerReader, end_of_last_month, first_of_last_month

# Rates from the ST-MAB-4 instructions (lines 4 and 5):
# https://www.mass.gov/info-details/form-st-mab-4-instructions-sales-tax-on-meals-return
STATE_RATE = 0.0625
LOCAL_RATE = 0.0075


class DurableMaMealsWorksheet(models.TransientModel):
    """Figures for the Massachusetts meals return, one row per location.

    Since the July 2024 period, meals tax is filed on the "Meals, Food &
    Beverage" (MFB) account in MassTaxConnect: one return with a section
    per location, or an Excel upload. DOR has not published line
    instructions for the MFB return; its instructions page only covers the
    earlier ST-MAB-4. The rows here use the ST-MAB-4 lines (1 to 6), which
    is our assumption about what each MFB location section asks for.
    UNVERIFIED: check them against the MFB screens before relying on them.

    Sales are split by location through the per-town taxes the location
    wizard creates. Sales taxed with the generic "MA Meals 6.25%" (no
    location set) are shown on their own row so they can be fixed.
    """

    _name = "durable.ma.meals.worksheet"
    _description = "MA Meals Return Worksheet (by location)"

    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )
    currency_id = fields.Many2one(related="company_id.currency_id")
    date_from = fields.Date(required=True, default=first_of_last_month)
    date_to = fields.Date(required=True, default=end_of_last_month)
    line_ids = fields.One2many(
        "durable.ma.meals.worksheet.line", "worksheet_id", compute="_compute_line_ids",
    )
    total_gross = fields.Monetary("1. Gross sales of meals", compute="_compute_line_ids")
    total_exempt = fields.Monetary("2. Exempt meals", compute="_compute_line_ids")
    total_taxable = fields.Monetary("3. Taxable sales", compute="_compute_line_ids")
    total_state = fields.Monetary("4. State tax (6.25%)", compute="_compute_line_ids")
    total_local = fields.Monetary("5. Local tax (0.75%)", compute="_compute_line_ids")
    total_due = fields.Monetary("6. Total", compute="_compute_line_ids")
    tax_collected = fields.Monetary("Meals tax collected per the ledger", compute="_compute_line_ids")
    difference = fields.Monetary("Collected minus line 6", compute="_compute_line_ids")
    unassigned = fields.Boolean(compute="_compute_line_ids")

    def _row(self, ledger, town):
        cur = self.currency_id
        extra = {"durable_ma_municipality_id": town.id or False}
        state = ledger.taxes(["meals_state"], **extra)
        local = ledger.taxes(["meals_local"], **extra)
        exempt = ledger.taxes(["meals_exempt"], **extra)
        taxable = cur.round(ledger.base(state))
        exempt_amount = cur.round(ledger.base(exempt))
        local_base = cur.round(ledger.base(local))
        state_tax = cur.round(taxable * STATE_RATE)
        local_tax = cur.round(local_base * LOCAL_RATE)
        return {
            "municipality_id": town.id or False,
            "gross": taxable + exempt_amount,
            "exempt": exempt_amount,
            "taxable": taxable,
            "state_tax": state_tax,
            "local_tax": local_tax,
            "total": state_tax + local_tax,
            "collected": cur.round(ledger.tax(state | local)),
        }

    @api.depends("company_id", "date_from", "date_to")
    def _compute_line_ids(self):
        for ws in self:
            ledger = LedgerReader(ws.env, ws.company_id, ws.date_from, ws.date_to)
            meals_taxes = ledger.taxes(["meals_state", "meals_local", "meals_exempt"])
            towns = meals_taxes.durable_ma_municipality_id.sorted("name")
            rows = [ws._row(ledger, town) for town in towns]
            rows.append(ws._row(ledger, ws.env["durable.ma.municipality"]))
            rows = [r for r in rows if r["gross"] or r["collected"]]
            ws.line_ids = [Command.clear()] + [Command.create(r) for r in rows]
            ws.total_gross = sum(r["gross"] for r in rows)
            ws.total_exempt = sum(r["exempt"] for r in rows)
            ws.total_taxable = sum(r["taxable"] for r in rows)
            ws.total_state = sum(r["state_tax"] for r in rows)
            ws.total_local = sum(r["local_tax"] for r in rows)
            ws.total_due = sum(r["total"] for r in rows)
            ws.tax_collected = sum(r["collected"] for r in rows)
            ws.difference = ws.tax_collected - ws.total_due
            ws.unassigned = any(not r["municipality_id"] for r in rows)

    def action_print(self):
        self.ensure_one()
        return self.env.ref("durable_l10n_us_ma.action_report_meals").report_action(self)


class DurableMaMealsWorksheetLine(models.TransientModel):
    _name = "durable.ma.meals.worksheet.line"
    _description = "MA Meals Return Worksheet Location"

    worksheet_id = fields.Many2one("durable.ma.meals.worksheet", ondelete="cascade")
    currency_id = fields.Many2one(related="worksheet_id.currency_id")
    municipality_id = fields.Many2one(
        "durable.ma.municipality", string="Location",
        help="Empty: sales taxed with the generic MA Meals tax, with no "
        "selling location set.",
    )
    gross = fields.Monetary("1. Gross sales")
    exempt = fields.Monetary("2. Exempt")
    taxable = fields.Monetary("3. Taxable")
    state_tax = fields.Monetary("4. State 6.25%")
    local_tax = fields.Monetary("5. Local 0.75%")
    total = fields.Monetary("6. Total")
    collected = fields.Monetary("Collected (ledger)")
