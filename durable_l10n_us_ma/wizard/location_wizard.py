from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tools import float_compare

# Statewide rates. Sources:
# - Meals 6.25%: https://www.mass.gov/guides/sales-tax-on-meals
# - Rooms 5.7% (5% plus an uncodified 0.7% surtax):
#   https://www.mass.gov/info-details/room-occupancy-excise-tax
MEALS_STATE_RATE = 6.25
ROOMS_STATE_RATE = 5.7


class DurableMaLocationWizard(models.TransientModel):
    """Set up a Massachusetts selling location for one town.

    The local meals excise is owed where the vendor sells the meal, not
    where the customer lives (DOR, Guide to Sales Tax on Meals), and room
    occupancy follows the property's town. Customer-based fiscal positions
    can't express that, so each selling location gets its own fiscal
    position. It replaces the generic "MA Meals 6.25%" and "MA Rooms" taxes
    with copies tied to the town:

    - meals: state 6.25% and, if adopted, local 0.75%;
    - rooms: state 5.7%, local rate, convention center fee and Cape Cod and
      Islands fund where they apply;
    - short-term rentals: the same plus the town's community impact fee.

    The per-town state taxes let the meals worksheet split sales by
    location, which the MassTaxConnect MFB return asks for. Set the fiscal
    position on the POS (or on invoices) for that location.

    Running it again for the same town reuses the taxes whose rate hasn't
    changed. When a town's rate has changed, the old tax is archived (its
    history stays) and a new one is added.
    """

    _name = "durable.ma.location.wizard"
    _description = "Massachusetts Selling Location"

    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company,
        domain=[("parent_id", "=", False)],
    )
    municipality_id = fields.Many2one(
        "durable.ma.municipality", string="City or Town", required=True,
    )
    date = fields.Date(
        "Rates in Force On", required=True, default=fields.Date.context_today,
        help="Pending rates whose effective date is on or before this date "
        "are used. Run the wizard again when a town's change takes effect.",
    )
    preview = fields.Html(compute="_compute_preview", sanitize=False)

    def _plan(self):
        """Return [(category, rate, generic xmlids)] for the town on the date.

        The generic taxes are the ones from the chart that the fiscal
        position replaces.
        """
        self.ensure_one()
        town, day = self.municipality_id, self.date
        both = ("durable_ma_rooms", "durable_ma_rooms_str")
        plan = [
            ("meals_state", MEALS_STATE_RATE, ("durable_ma_meals",)),
            ("meals_local", town._meals_local_rate(day), ("durable_ma_meals",)),
            ("meals_exempt", 0.0, ("durable_ma_meals_exempt",)),
            ("rooms_state", ROOMS_STATE_RATE, both),
            ("rooms_local", town._rooms_local_rate(day), both),
            ("rooms_convention", town._convention_center_rate(day), both),
            ("rooms_cape", town._cape_fund_rate(day), both),
            ("rooms_impact", town._impact_fee_rate(day), ("durable_ma_rooms_str",)),
        ]
        # A local option at 0% means "not adopted": no tax for it. The state
        # taxes and the exempt line always get a per-town copy.
        keep_zero = {"meals_state", "meals_exempt", "rooms_state"}
        return [p for p in plan if p[0] in keep_zero or p[1]]

    @api.depends("municipality_id", "date")
    def _compute_preview(self):
        labels = dict(self.env["account.tax"]._fields["durable_ma_tax_category"].selection)
        for wizard in self:
            if not wizard.municipality_id or not wizard.date:
                wizard.preview = False
                continue
            rows = Markup("").join(
                Markup("<tr><td>%s</td><td class='text-end'>%s%%</td></tr>")
                % (labels[cat], f"{rate:g}")
                for cat, rate, _generic in wizard._plan()
                if cat != "meals_exempt"
            )
            wizard.preview = Markup(
                "<table class='table table-sm'><thead><tr><th>%s</th><th class='text-end'>%s</th></tr>"
                "</thead><tbody>%s</tbody></table>"
            ) % (escape(wizard.municipality_id.display_name), wizard.date, rows)

    def _generic(self, xmlid):
        tax = self.env["account.chart.template"].with_company(self.company_id).ref(
            xmlid, raise_if_not_found=False
        )
        if not tax:
            raise UserError(self.env._(
                "The Massachusetts taxes are missing from %(company)s. Install the US "
                "chart of accounts for it first.", company=self.company_id.name,
            ))
        return tax

    def _tax_name(self, category, rate):
        town = self.municipality_id.name
        names = {
            "meals_state": "MA Meals %(rate)s%% (%(town)s)",
            "meals_local": "MA Meals Local %(rate)s%% (%(town)s)",
            "meals_exempt": "MA Meals Exempt 0%% (%(town)s)",
            "rooms_state": "MA Rooms %(rate)s%% (%(town)s)",
            "rooms_local": "MA Rooms Local %(rate)s%% (%(town)s)",
            "rooms_convention": "MA Rooms Convention Center %(rate)s%% (%(town)s)",
            "rooms_cape": "MA Rooms Cape and Islands %(rate)s%% (%(town)s)",
            "rooms_impact": "MA Rooms STR Impact Fee %(rate)s%% (%(town)s)",
        }
        return names[category] % {"rate": f"{rate:g}", "town": town}

    def _find_or_create_tax(self, category, rate, generics, fiscal_position):
        Tax = self.env["account.tax"].with_context(active_test=False)
        candidates = Tax.search([
            ("company_id", "=", self.company_id.id),
            ("durable_ma_municipality_id", "=", self.municipality_id.id),
            ("durable_ma_tax_category", "=", category),
            ("type_tax_use", "=", "sale"),
        ], order="id desc")
        tax = candidates.filtered(lambda t: float_compare(t.amount, rate, precision_digits=4) == 0)[:1]
        if tax:
            tax.active = True
        else:
            # Copy the generic tax so the new one gets its tax group, payable
            # account and repartition lines.
            tax = generics[0].copy({
                "name": self._tax_name(category, rate),
                "amount": rate,
                "durable_ma_tax_category": category,
                "durable_ma_municipality_id": self.municipality_id.id,
                "fiscal_position_ids": [Command.clear()],
            })
        tax.write({
            "fiscal_position_ids": [Command.link(fiscal_position.id)],
            "original_tax_ids": [Command.set(generics.ids)],
        })
        if category == "meals_local":
            # Its own group, so receipts and invoices show the local excise on
            # its own line. TIR 09-13 (G.L. c. 64L, s. 5) allows a combined
            # line only if labeled "state and local tax"; separate lines need
            # no menu notice and match the return, which figures each tax on
            # gross receipts.
            tax.write({
                "tax_group_id": self._meals_local_group().id,
                "description": "MA Local Meals Tax",
                "invoice_label": "MA Local Meals Tax",
            })
        return tax

    def _meals_local_group(self):
        chart = self.env["account.chart.template"].with_company(self.company_id)
        group = chart.ref("durable_ma_tax_group_meals_local", raise_if_not_found=False)
        if not group:
            # Companies set up before the group existed: reload this module's
            # chart data (idempotent, as in the post-init hook).
            chart._durable_ma_load_data(self.company_id)
            group = chart.ref("durable_ma_tax_group_meals_local")
        return group

    def _fiscal_position(self):
        FiscalPosition = self.env["account.fiscal.position"].with_context(active_test=False)
        fiscal_position = FiscalPosition.search([
            ("company_id", "=", self.company_id.id),
            ("durable_ma_municipality_id", "=", self.municipality_id.id),
        ], limit=1)
        if not fiscal_position:
            fiscal_position = FiscalPosition.create({
                "name": self.env._("MA %(town)s (selling location)", town=self.municipality_id.name),
                "company_id": self.company_id.id,
                "auto_apply": False,
                "durable_ma_municipality_id": self.municipality_id.id,
            })
        fiscal_position.active = True
        return fiscal_position

    def _link_domestic_taxes(self, fiscal_position, replaced):
        """Keep the company's domestic taxes usable at the location.

        A fiscal position drops a tax it doesn't map unless the tax has no
        fiscal position or lists this one. A selling location is domestic,
        so the domestic taxes it doesn't replace (sales tax, for example)
        pass through unchanged.
        """
        domestic = self.company_id.domestic_fiscal_position_id
        if not domestic:
            return
        taxes = self.env["account.tax"].search([
            ("company_id", "=", self.company_id.id),
            ("fiscal_position_ids", "in", domestic.ids),
            ("fiscal_position_ids", "not in", fiscal_position.ids),
        ]) - replaced
        taxes.write({"fiscal_position_ids": [Command.link(fiscal_position.id)]})

    def _apply(self):
        self.ensure_one()
        fiscal_position = self._fiscal_position()
        wanted = self.env["account.tax"]
        replaced = self.env["account.tax"]
        for category, rate, xmlids in self._plan():
            generics = self.env["account.tax"].union(self._generic(x) for x in xmlids)
            replaced |= generics
            wanted |= self._find_or_create_tax(category, rate, generics, fiscal_position)
        self._link_domestic_taxes(fiscal_position, replaced)
        # Taxes from an earlier run whose rate no longer applies: archive them
        # so they drop out of the mapping. Posted entries keep them.
        stale = fiscal_position.tax_ids.filtered(
            lambda t: t.durable_ma_municipality_id == self.municipality_id
        ) - wanted
        stale.write({
            "fiscal_position_ids": [Command.unlink(fiscal_position.id)],
            "active": False,
        })
        return fiscal_position

    def action_apply(self):
        self.ensure_one()
        fiscal_position = self._apply()
        return {
            "type": "ir.actions.act_window",
            "res_model": "account.fiscal.position",
            "res_id": fiscal_position.id,
            "view_mode": "form",
            "target": "current",
        }
