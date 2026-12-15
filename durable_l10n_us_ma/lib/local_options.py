"""Which local option rate applies on a date.

Pure Python with no Odoo imports.

The DLS Municipal Databank lists, for each town and each local option, the
current rate with its effective date and, when a town has voted a change,
a pending rate with its date. The local meals excise "generally takes effect
on the first day of the calendar quarter following 30 days after being
accepted" (DOR, Guide to Sales Tax on Meals); the databank gives that day,
so nothing here works it out from a vote date.

Sources:
- https://www.mass.gov/info-details/local-options-data-and-reporting
- https://www.mass.gov/guides/sales-tax-on-meals
"""

import datetime


def _as_date(value):
    if not value:
        return None
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    return datetime.date.fromisoformat(str(value))


def rate_on(day, rate=0.0, start=None, pending_rate=0.0, pending_start=None):
    """Return the rate (percent) in force on ``day``.

    - Before ``start`` nothing is in force, so the rate is 0. The databank
      lists some adoptions whose date is still in the future.
    - From ``pending_start`` on, the pending rate replaces the current one.
    - A rate with no date is treated as not adopted.
    """
    day = _as_date(day)
    start = _as_date(start)
    pending_start = _as_date(pending_start)
    if pending_start and day >= pending_start:
        return float(pending_rate or 0.0)
    if start and day >= start:
        return float(rate or 0.0)
    return 0.0
