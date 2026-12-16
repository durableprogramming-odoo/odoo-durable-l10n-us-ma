import datetime
from decimal import Decimal

from freezegun import freeze_time

from odoo.exceptions import ValidationError
from odoo.tests import BaseCase, TransactionCase, tagged

from ..lib import earned_sick_time as est


@tagged("post_install", "-at_install")
class TestEarnedSickTimeLib(BaseCase):

    def test_accrual_rate(self):
        self.assertEqual(est.accrued_hours(30), Decimal(1))
        self.assertEqual(est.accrued_hours(29), Decimal(29) / 30)
        self.assertEqual(est.accrued_hours(1200), Decimal(40))

    def test_odoo_rate_never_short(self):
        # Odoo stores the rate with 5 decimals. 0.03334 must give at least
        # what the law gives, for every whole number of hours up to a year.
        for hours in range(1, 2081):
            self.assertGreaterEqual(Decimal(str(est.ODOO_RATE)) * hours, est.accrued_hours(hours))

    def test_waiting_period(self):
        self.assertEqual(est.first_use_date(datetime.date(2026, 1, 1)), datetime.date(2026, 4, 1))
        self.assertEqual(est.first_use_date(datetime.date(2026, 11, 15)), datetime.date(2027, 2, 13))

    def test_paid_threshold(self):
        self.assertFalse(est.must_be_paid(10.99))
        self.assertTrue(est.must_be_paid(11))


@tagged("post_install", "-at_install")
class TestEarnedSickTimeOdoo(TransactionCase):
    """What hr_holidays does with the shipped plans.

    The finding these tests pin down: with hr_holidays alone, the "hourly"
    accrual counts the hours on the employee's working schedule (minus time
    off not eligible for accrual), not hours actually worked. An employee
    with no attendance at all still accrues.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.est_type = cls.env.ref("durable_l10n_us_ma_hr.leave_type_earned_sick_time")
        cls.pfml_type = cls.env.ref("durable_l10n_us_ma_hr.leave_type_pfml")
        cls.plan = cls.env.ref("durable_l10n_us_ma_hr.accrual_plan_earned_sick_time")
        cls.frontload = cls.env.ref("durable_l10n_us_ma_hr.accrual_plan_earned_sick_time_frontload")
        # durable_l10n_us_ma_hr_attendance (auto-installed with Attendances)
        # moves the plan to "Per Hour Worked". These tests are about
        # hr_holidays on its own, so pin the shipped frequency.
        cls.plan.level_ids.frequency = "hourly"
        cls.calendar = cls.env["resource.calendar"].create({
            "name": "40 hours",
            "hours_per_day": 8,
            "attendance_ids": [
                (0, 0, {"dayofweek": str(d), "hour_from": 8, "hour_to": 16})
                for d in range(5)
            ],
        })
        cls.employee = cls.env["hr.employee"].create({
            "name": "Pat Worker",
            "resource_calendar_id": cls.calendar.id,
            "tz": "UTC",
            "contract_date_start": "2026-01-01",
        })
        cls.employee.version_id.date_version = "2026-01-01"

    def _allocation(self, plan, date_from):
        allocation = self.env["hr.leave.allocation"].with_context(tracking_disable=True).create({
            "name": "MA EST",
            "accrual_plan_id": plan.id,
            "employee_id": self.employee.id,
            "work_entry_type_id": self.est_type.id,
            "number_of_days": 0,
            "date_from": date_from,
        })
        allocation.action_approve()
        return allocation

    def test_plan_shape(self):
        level = self.plan.level_ids
        self.assertEqual(level.frequency, "hourly")
        self.assertAlmostEqual(level.added_value, est.ODOO_RATE)
        self.assertEqual(level.maximum_leave_yearly, 40)
        self.assertEqual(level.max_carriedover_duration, 40)
        self.assertTrue(self.plan.is_based_on_worked_time)
        self.assertTrue(self.pfml_type.unpaid)
        self.assertFalse(self.pfml_type.requires_allocation)

    def test_accrues_on_scheduled_hours_without_attendance(self):
        with freeze_time("2026-01-05"):
            allocation = self._allocation(self.plan, "2026-01-05")
        # Four weeks, 160 scheduled hours, and no attendance recorded at all.
        with freeze_time("2026-02-02"):
            allocation._update_accrual()
        self.assertAlmostEqual(allocation.number_of_hours, 160 * est.ODOO_RATE, places=2)

    def test_unpaid_time_off_does_not_accrue(self):
        with freeze_time("2026-01-05"):
            allocation = self._allocation(self.plan, "2026-01-05")
            leave = self.env["hr.leave"].create({
                "name": "PFML",
                "employee_id": self.employee.id,
                "work_entry_type_id": self.pfml_type.id,
                "request_date_from": "2026-01-07",
                "request_date_to": "2026-01-07",
            })
            leave.action_approve()
        with freeze_time("2026-02-02"):
            allocation._update_accrual()
        self.assertAlmostEqual(allocation.number_of_hours, 152 * est.ODOO_RATE, places=2)

    def test_yearly_cap_and_carryover(self):
        with freeze_time("2026-01-01"):
            allocation = self._allocation(self.plan, "2026-01-01")
        with freeze_time("2026-12-31"):
            allocation._update_accrual()
        self.assertAlmostEqual(allocation.number_of_hours, 40.0, places=2)
        # January 2027: 40 hours carried over, accrual starts again. 2027-01-01
        # to 2027-02-01 has 21 working days (168 hours).
        with freeze_time("2027-02-01"):
            allocation._update_accrual()
        self.assertAlmostEqual(allocation.number_of_hours, 40 + 168 * est.ODOO_RATE, places=1)

    def test_frontload_created_before_year_start(self):
        # Allocation entered in December for the year starting January 1:
        # the daily cron grants the 40 hours on January 1.
        with freeze_time("2025-12-15"):
            allocation = self._allocation(self.frontload, "2026-01-01")
        with freeze_time("2026-01-01"):
            allocation._update_accrual()
        self.assertAlmostEqual(allocation.number_of_hours, 40.0, places=2)

    def test_frontload_mid_year_prorated(self):
        # A finding, not a wish: an allocation created on its own start date
        # (a mid-year hire) gets a share of the 40 hours prorated on the days
        # left in the year (184 of 365 from July 1) on the next cron run,
        # then 40 hours on January 1. On 19.0 it got nothing until January 1.
        with freeze_time("2026-07-01"):
            allocation = self._allocation(self.frontload, "2026-07-01")
        self.assertAlmostEqual(allocation.number_of_hours, 0.0, places=2)
        with freeze_time("2026-07-02"):
            allocation._update_accrual()
        self.assertAlmostEqual(allocation.number_of_hours, 40 * 184 / 365, places=2)
        with freeze_time("2026-12-31"):
            allocation._update_accrual()
        self.assertAlmostEqual(allocation.number_of_hours, 40 * 184 / 365, places=2)
        with freeze_time("2027-01-01"):
            allocation._update_accrual()
        self.assertAlmostEqual(allocation.number_of_hours, 40.0, places=2)

    def _sick_leave(self, day, hours=None):
        vals = {
            "name": "sick",
            "employee_id": self.employee.id,
            "work_entry_type_id": self.est_type.id,
            "request_date_from": day,
            "request_date_to": day,
        }
        if hours:
            vals.update({"request_duration": "specific", "request_hour_from": 8, "request_hour_to": 8 + hours})
        return self.env["hr.leave"].create(vals)

    def test_waiting_period(self):
        self.env["hr.leave.allocation"].create({
            "name": "EST", "employee_id": self.employee.id, "work_entry_type_id": self.est_type.id,
            "number_of_days": 5, "date_from": "2026-01-01",
        }).action_approve()
        # Hired 2026-01-01: first use 2026-04-01.
        with self.assertRaises(ValidationError):
            self._sick_leave("2026-03-31")
        self.assertTrue(self._sick_leave("2026-04-01"))

    def test_minimum_one_hour(self):
        self.env["hr.leave.allocation"].create({
            "name": "EST", "employee_id": self.employee.id, "work_entry_type_id": self.est_type.id,
            "number_of_days": 5, "date_from": "2026-01-01",
        }).action_approve()
        with self.assertRaises(ValidationError):
            self._sick_leave("2026-06-02", hours=0.5)
        self.assertTrue(self._sick_leave("2026-06-03", hours=1))
