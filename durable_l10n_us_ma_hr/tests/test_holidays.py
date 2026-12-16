import datetime

from odoo.tests import BaseCase, TransactionCase, tagged

from ..lib.holidays import ma_holidays


@tagged("post_install", "-at_install")
class TestMaHolidaysLib(BaseCase):

    def test_2026(self):
        expected = [
            ("2026-01-01", "New Year's Day"),
            ("2026-01-19", "Martin Luther King, Jr. Day"),
            ("2026-02-16", "Washington's Birthday"),
            ("2026-04-20", "Patriots' Day"),
            ("2026-05-25", "Memorial Day"),
            ("2026-06-19", "Juneteenth"),
            ("2026-07-04", "Independence Day"),  # Saturday: no move
            ("2026-09-07", "Labor Day"),
            ("2026-10-12", "Columbus Day"),
            ("2026-11-11", "Veterans' Day"),
            ("2026-11-26", "Thanksgiving Day"),
            ("2026-12-25", "Christmas Day"),
        ]
        self.assertEqual([(d.isoformat(), n) for d, n in ma_holidays(2026)], expected)

    def test_patriots_day_third_monday_of_april(self):
        # Earliest and latest possible dates.
        self.assertEqual(dict((n, d) for d, n in ma_holidays(2024))["Patriots' Day"], datetime.date(2024, 4, 15))
        self.assertEqual(dict((n, d) for d, n in ma_holidays(2027))["Patriots' Day"], datetime.date(2027, 4, 19))
        self.assertEqual(dict((n, d) for d, n in ma_holidays(2022))["Patriots' Day"], datetime.date(2022, 4, 18))
        self.assertEqual(dict((n, d) for d, n in ma_holidays(2029))["Patriots' Day"], datetime.date(2029, 4, 16))
        self.assertEqual(dict((n, d) for d, n in ma_holidays(2025))["Patriots' Day"], datetime.date(2025, 4, 21))

    def test_sunday_moves_to_monday(self):
        days = dict((n, d) for d, n in ma_holidays(2027))
        self.assertEqual(days["Independence Day (observed)"], datetime.date(2027, 7, 5))
        # Juneteenth 2033 is a Sunday.
        days = dict((n, d) for d, n in ma_holidays(2033))
        self.assertEqual(days["Juneteenth (observed)"], datetime.date(2033, 6, 20))
        # Saturday stays: Juneteenth 2027.
        days = dict((n, d) for d, n in ma_holidays(2027))
        self.assertEqual(days["Juneteenth"], datetime.date(2027, 6, 19))

    def test_suffolk_only_on_request(self):
        names = [n for _d, n in ma_holidays(2026)]
        self.assertNotIn("Evacuation Day (Suffolk County)", names)
        days = dict((n, d) for d, n in ma_holidays(2026, suffolk=True))
        self.assertEqual(len(days), 14)
        self.assertEqual(days["Evacuation Day (Suffolk County)"], datetime.date(2026, 3, 17))
        self.assertEqual(days["Bunker Hill Day (Suffolk County)"], datetime.date(2026, 6, 17))
        # March 17, 2024 was a Sunday.
        days = dict((n, d) for d, n in ma_holidays(2024, suffolk=True))
        self.assertEqual(days["Evacuation Day (Suffolk County) (observed)"], datetime.date(2024, 3, 18))


@tagged("post_install", "-at_install")
class TestMaHolidayWizard(TransactionCase):

    def _count(self):
        return self.env["resource.calendar.leaves"].search_count([
            ("resource_id", "=", False), ("company_id", "=", self.env.company.id),
            ("date_from", ">=", "2026-01-01"), ("date_from", "<", "2027-01-02"),
        ])

    def test_generate_is_idempotent(self):
        before = self._count()
        self.env["durable.ma.holiday.wizard"].create({"year": 2026}).action_generate()
        self.assertEqual(self._count(), before + 12)
        self.env["durable.ma.holiday.wizard"].create({"year": 2026}).action_generate()
        self.assertEqual(self._count(), before + 12)
        self.env["durable.ma.holiday.wizard"].create({"year": 2026, "suffolk": True}).action_generate()
        self.assertEqual(self._count(), before + 14)

    def test_times_are_local_midnight(self):
        self.env.company.tz = "America/New_York"
        self.env["durable.ma.holiday.wizard"].create({"year": 2026}).action_generate()
        patriots = self.env["resource.calendar.leaves"].search([
            ("name", "=", "Patriots' Day"), ("company_id", "=", self.env.company.id),
        ])
        self.assertEqual(len(patriots), 1)
        # Midnight Eastern in April (EDT, UTC-4) is 04:00 UTC.
        self.assertEqual(patriots.date_from, datetime.datetime(2026, 4, 20, 4, 0))

    def test_skips_us_federal_holidays(self):
        # Odoo 20 loads the US federal holidays for US companies on its own
        # (a monthly cron). The days both lists share are skipped instead of
        # failing on hr_holidays' overlap check; Patriots' Day is added.
        company = self.env.company
        company.country_id = self.env.ref("base.us")
        company.tz = "America/New_York"
        Leaves = self.env["resource.calendar.leaves"]
        federal = Leaves._prepare_public_holidays_data(
            datetime.date(2026, 1, 1), datetime.date(2026, 12, 31)
        )["prepared_public_holidays"][company.id]
        Leaves.create(federal)
        before = self._count()
        self.env["durable.ma.holiday.wizard"].create({"year": 2026}).action_generate()
        self.assertEqual(self._count(), before + 1)
        self.assertEqual(Leaves.search_count([
            ("name", "=", "Patriots' Day"), ("company_id", "=", company.id),
        ]), 1)

    def test_skips_days_that_already_have_a_holiday(self):
        # A holiday entered by hand on July 4 under another name: hr_holidays
        # refuses two holidays on the same working hours, so the wizard
        # skips that day instead of failing.
        Leaves = self.env["resource.calendar.leaves"]
        domain = [("resource_id", "=", False), ("company_id", "=", self.env.company.id),
                  ("date_from", ">=", "2026-01-01"), ("date_from", "<", "2027-01-02")]
        Leaves.create({
            "name": "Fourth of July",
            "company_id": self.env.company.id,
            "calendar_id": False,
            "date_from": datetime.datetime(2026, 7, 4, 4, 0),
            "date_to": datetime.datetime(2026, 7, 5, 3, 59, 59),
        })
        before = Leaves.search_count(domain)
        self.env["durable.ma.holiday.wizard"].create({"year": 2026}).action_generate()
        self.assertEqual(Leaves.search_count(domain), before + 11)
        self.assertFalse(Leaves.search_count([("name", "=", "Independence Day"),
                                              ("company_id", "=", self.env.company.id)]))
