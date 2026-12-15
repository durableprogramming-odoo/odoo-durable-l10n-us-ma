from freezegun import freeze_time

from odoo.tests import TransactionCase, tagged

from odoo.addons.durable_l10n_us_ma_hr.lib.earned_sick_time import ODOO_RATE


@tagged("post_install", "-at_install")
class TestWorkedHours(TransactionCase):
    """With Attendances installed, accrual follows check-ins, not the
    schedule."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.plan = cls.env.ref("durable_l10n_us_ma_hr.accrual_plan_earned_sick_time")
        cls.est_type = cls.env.ref("durable_l10n_us_ma_hr.leave_type_earned_sick_time")
        cls.calendar = cls.env["resource.calendar"].create({
            "name": "40 hours, UTC",
            "tz": "UTC",
            "hours_per_day": 8,
            "attendance_ids": [
                (0, 0, {"name": f"day {d}", "dayofweek": str(d), "hour_from": 8, "hour_to": 16, "day_period": "morning"})
                for d in range(5)
            ],
        })
        cls.employee = cls.env["hr.employee"].create({
            "name": "Pat Worker", "resource_calendar_id": cls.calendar.id, "tz": "UTC",
        })

    def test_level_switched(self):
        self.assertEqual(self.plan.level_ids.frequency, "worked_hours")

    def test_accrues_on_attendance(self):
        with freeze_time("2026-01-05"):
            allocation = self.env["hr.leave.allocation"].with_context(tracking_disable=True).create({
                "name": "MA EST",
                "accrual_plan_id": self.plan.id,
                "employee_id": self.employee.id,
                "holiday_status_id": self.est_type.id,
                "number_of_days": 0,
                "allocation_type": "accrual",
                "date_from": "2026-01-05",
            })
            allocation.action_approve()
        # Scheduled 40 hours that week; checked in for 6 hours on Tuesday only.
        self.env["hr.attendance"].create({
            "employee_id": self.employee.id,
            "check_in": "2026-01-06 08:00:00",
            "check_out": "2026-01-06 14:00:00",
        })
        with freeze_time("2026-01-12"):
            allocation._update_accrual()
        self.assertAlmostEqual(allocation.number_of_hours_display, 6 * ODOO_RATE, places=3)
