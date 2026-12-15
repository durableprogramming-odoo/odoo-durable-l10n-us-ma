from odoo import fields, models

from ..lib.local_options import rate_on

# Statewide rates, for the per-town wizard. Sources:
# - Convention Center Financing fee 2.75%:
#   https://www.mass.gov/info-details/room-occupancy-excise-tax (TIR 05-01)
CONVENTION_CENTER_RATE = 2.75


class DurableMaMunicipality(models.Model):
    """One of the 351 Massachusetts cities and towns, with its local option
    meals and room occupancy rates.

    Loaded from the DLS Municipal Databank (see tools/dls-export/SOURCES.md
    in the product). Each option has the rate in force and its effective
    date, plus a pending rate and date when the town has voted a change.
    Rates are percentages, as on Odoo taxes.
    """

    _name = "durable.ma.municipality"
    _description = "Massachusetts City or Town"
    _order = "name"
    _rec_names_search = ["name", "dor_code"]

    name = fields.Char(required=True)
    dor_code = fields.Char(
        "DOR Code", required=True, size=3,
        help="The three-digit code DOR and DLS use for the town (001-351).",
    )
    meals_rate = fields.Float("Local Meals Rate (%)", digits=(5, 4))
    meals_date = fields.Date("Local Meals Effective")
    meals_pending_rate = fields.Float("Pending Local Meals Rate (%)", digits=(5, 4))
    meals_pending_date = fields.Date("Pending Local Meals Effective")
    rooms_rate = fields.Float("Local Rooms Rate (%)", digits=(5, 4))
    rooms_date = fields.Date("Local Rooms Effective")
    rooms_pending_rate = fields.Float("Pending Local Rooms Rate (%)", digits=(5, 4))
    rooms_pending_date = fields.Date("Pending Local Rooms Effective")
    impact_fee_rate = fields.Float("STR Community Impact Fee (%)", digits=(5, 4))
    impact_fee_date = fields.Date("STR Impact Fee Effective")
    impact_fee_professionally_managed = fields.Boolean(
        "Fee on Professionally Managed Units",
        help="The town applies the community impact fee to operators with "
        "more than one unit in the town.",
    )
    impact_fee_two_three_family = fields.Boolean(
        "Fee on 2-3 Family Homes",
        help="The town applies the community impact fee to units in an "
        "owner-occupied two- or three-family home.",
    )
    cape_fund_rate = fields.Float("Cape Cod and Islands Fund (%)", digits=(5, 4))
    cape_fund_date = fields.Date("Cape Cod and Islands Fund Effective")
    convention_center_fee = fields.Boolean(
        "Convention Center Fee",
        help="Boston, Cambridge, Chicopee, Springfield, West Springfield and "
        "Worcester add a 2.75% Convention Center Financing fee to room "
        "occupancy (TIR 05-01). Not a local vote.",
    )

    _dor_code_unique = models.Constraint("UNIQUE(dor_code)", "Each DOR code is used once.")

    def _compute_display_name(self):
        for town in self:
            town.display_name = f"{town.name} ({town.dor_code})" if town.dor_code else town.name

    def _meals_local_rate(self, day):
        self.ensure_one()
        return rate_on(day, self.meals_rate, self.meals_date, self.meals_pending_rate, self.meals_pending_date)

    def _rooms_local_rate(self, day):
        self.ensure_one()
        return rate_on(day, self.rooms_rate, self.rooms_date, self.rooms_pending_rate, self.rooms_pending_date)

    def _impact_fee_rate(self, day):
        self.ensure_one()
        return rate_on(day, self.impact_fee_rate, self.impact_fee_date)

    def _cape_fund_rate(self, day):
        self.ensure_one()
        return rate_on(day, self.cape_fund_rate, self.cape_fund_date)

    def _convention_center_rate(self, day):
        self.ensure_one()
        return CONVENTION_CENTER_RATE if self.convention_center_fee else 0.0
