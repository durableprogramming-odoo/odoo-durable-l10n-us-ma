"""Massachusetts earned sick time rules, M.G.L. c.149, s.148C and
940 CMR 33.00. Pure Python with no Odoo imports.

- Accrual: 1 hour for every 30 hours worked, overtime included
  (33.03(4)), up to 40 hours a benefit year (33.03(8)).
- Carryover: up to 40 unused hours into the next benefit year
  (33.03(10)); use stays capped at 40 hours a year.
- Use: from the 90th calendar day after hire (33.03(14)), in increments of
  at least one hour (33.03(29)).
- Paid when the employer averaged 11 or more employees over the prior
  benefit year (33.04(1)); unpaid otherwise.
- Front-loading 40 hours at the start of the benefit year replaces
  accrual tracking and rollover (33.07(4)).

Sources:
- https://www.mass.gov/info-details/mass-general-laws-c149-ss-148c
- https://www.mass.gov/doc/earned-sick-time-regulations-940-cmr-3300-et-seq/download
"""

import datetime
from decimal import Decimal

HOURS_WORKED_PER_HOUR = 30
YEARLY_CAP = 40
CARRYOVER_CAP = 40
WAITING_DAYS = 90
MIN_INCREMENT_HOURS = 1
PAID_THRESHOLD_EMPLOYEES = 11

# Odoo's accrual milestone stores the rate with 5 decimals. 1/30 rounds to
# 0.03333, which falls 0.01% short (30 hours give 0.9999). 0.03334 errs the
# other way: 30 hours give 1.0002, which is never less than the law requires,
# and the 40-hour yearly cap still applies.
ODOO_RATE = 0.03334


def accrued_hours(hours_worked):
    """Hours of sick time earned by ``hours_worked``, before any cap, exact."""
    return Decimal(str(hours_worked)) / HOURS_WORKED_PER_HOUR


def first_use_date(hire_date):
    """First day an employee may use earned sick time: the 90th calendar day
    after the hire date (day 1 being the day after hire)."""
    return hire_date + datetime.timedelta(days=WAITING_DAYS)


def must_be_paid(average_employees):
    """Paid if the employer averaged 11 or more employees in the prior
    benefit year (940 CMR 33.04(1))."""
    return average_employees >= PAID_THRESHOLD_EMPLOYEES
