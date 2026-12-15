import datetime

from odoo import api, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare


class HrLeave(models.Model):
    _inherit = "hr.leave"

    @api.constrains("holiday_status_id", "employee_id", "request_date_from", "number_of_hours")
    def _check_durable_ma_rules(self):
        for leave in self:
            leave_type = leave.holiday_status_id
            if leave_type.durable_ma_waiting_days and leave.employee_id:
                hired = leave.employee_id.sudo()._get_first_contract_date(no_gap=True)
                start = leave.request_date_from or (leave.date_from and leave.date_from.date())
                if hired and start:
                    first_day = hired + datetime.timedelta(days=leave_type.durable_ma_waiting_days)
                    if start < first_day:
                        raise ValidationError(self.env._(
                            "%(employee)s can use %(type)s from %(date)s, %(days)s days "
                            "after the first contract date.",
                            employee=leave.employee_id.name, type=leave_type.name,
                            date=first_day, days=leave_type.durable_ma_waiting_days,
                        ))
            if leave_type.durable_ma_min_hours and leave.number_of_hours and float_compare(
                leave.number_of_hours, leave_type.durable_ma_min_hours, precision_digits=2
            ) < 0:
                raise ValidationError(self.env._(
                    "%(type)s is taken in steps of at least %(hours)s hour(s).",
                    type=leave_type.name, hours=leave_type.durable_ma_min_hours,
                ))
