import datetime

import pytz

from odoo import fields, models

from ..lib.holidays import ma_holidays


class DurableMaHolidayWizard(models.TransientModel):
    """Add a year's Massachusetts legal holidays as public holidays.

    Massachusetts private employers don't have to give these days off or pay
    for them; this is for companies that follow the state calendar. Suffolk
    County's Evacuation Day and Bunker Hill Day are an option. Running it
    twice for the same year adds nothing the second time. A day that already
    has a holiday for the company and schedule, under any name, is skipped:
    two holidays can't overlap for the same working hours.
    """

    _name = "durable.ma.holiday.wizard"
    _description = "Generate Massachusetts Public Holidays"

    year = fields.Integer(required=True, default=lambda self: fields.Date.today().year)
    suffolk = fields.Boolean(
        "Suffolk County",
        help="Add Evacuation Day (March 17) and Bunker Hill Day (June 17), "
        "which are holidays in Suffolk County only.",
    )
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )
    calendar_id = fields.Many2one(
        "resource.calendar",
        string="Working Hours",
        domain="[('company_id', 'in', [company_id, False])]",
        help="Leave empty to apply the holidays to every working schedule. For "
        "Suffolk County holidays, pick the schedule used by staff there.",
    )

    def _tz(self):
        calendar = self.calendar_id or self.company_id.resource_calendar_id
        return pytz.timezone(calendar.tz or "America/New_York")

    def _holiday_vals(self):
        tz = self._tz()
        vals = []
        for day, name in ma_holidays(self.year, suffolk=self.suffolk):
            start = tz.localize(datetime.datetime.combine(day, datetime.time.min))
            end = tz.localize(datetime.datetime.combine(day, datetime.time(23, 59, 59)))
            vals.append({
                "name": name,
                "date_from": start.astimezone(pytz.utc).replace(tzinfo=None),
                "date_to": end.astimezone(pytz.utc).replace(tzinfo=None),
                "calendar_id": self.calendar_id.id,
                "company_id": self.company_id.id,
                "resource_id": False,
            })
        return vals

    def action_generate(self):
        self.ensure_one()
        Leaves = self.env["resource.calendar.leaves"].with_company(self.company_id)
        to_create = []
        for vals in self._holiday_vals():
            # Same test as hr_holidays' overlap constraint: a holiday for all
            # schedules blocks every schedule, and the reverse. A day that
            # already has a holiday, under any name, is skipped.
            domain = [
                ("resource_id", "=", False),
                ("company_id", "=", self.company_id.id),
                ("date_from", "<=", vals["date_to"]),
                ("date_to", ">=", vals["date_from"]),
            ]
            if vals["calendar_id"]:
                domain.append(("calendar_id", "in", [vals["calendar_id"], False]))
            if not Leaves.search_count(domain, limit=1):
                to_create.append(vals)
        Leaves.create(to_create)
        action = self.env["ir.actions.act_window"]._for_xml_id("hr_holidays.open_view_public_holiday")
        action["context"] = {}
        return action
