"""Massachusetts legal holidays, per M.G.L. c.4, s.7, clause 18.

Pure Python with no Odoo imports.

The Secretary of the Commonwealth lists the holidays and says: "Whenever a
holiday falls on a Sunday, it is observed on the following Monday." There
is no rule for Saturday. Patriots' Day (third Monday in April) and
Juneteenth (June 19) are statewide.

Evacuation Day (March 17) and Bunker Hill Day (June 17) are holidays in
Suffolk County only; state and municipal offices there stay open. They are
returned only when asked for. The Sunday-to-Monday rule is applied to them
too; the SOS page states it for the state list, so that part is our reading.

Source: https://www.sec.state.ma.us/divisions/cis/legal-holidays.htm
"""

import datetime

MONDAY, THURSDAY, SUNDAY = 0, 3, 6


def nth_weekday(year, month, weekday, n):
    """The n-th ``weekday`` of a month (n >= 1)."""
    first = datetime.date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + datetime.timedelta(days=offset + 7 * (n - 1))


def last_weekday(year, month, weekday):
    """The last ``weekday`` of a month."""
    if month == 12:
        last = datetime.date(year, 12, 31)
    else:
        last = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
    return last - datetime.timedelta(days=(last.weekday() - weekday) % 7)


def ma_holidays(year, suffolk=False):
    """Return a list of (date, name) for the year, in date order.

    The date is the day observed: a Sunday holiday is listed on the Monday,
    with "(observed)" added to the name. With ``suffolk``, Evacuation Day
    and Bunker Hill Day are included.
    """
    days = [
        (datetime.date(year, 1, 1), "New Year's Day"),
        (nth_weekday(year, 1, MONDAY, 3), "Martin Luther King, Jr. Day"),
        (nth_weekday(year, 2, MONDAY, 3), "Washington's Birthday"),
        (nth_weekday(year, 4, MONDAY, 3), "Patriots' Day"),
        (last_weekday(year, 5, MONDAY), "Memorial Day"),
        (datetime.date(year, 6, 19), "Juneteenth"),
        (datetime.date(year, 7, 4), "Independence Day"),
        (nth_weekday(year, 9, MONDAY, 1), "Labor Day"),
        (nth_weekday(year, 10, MONDAY, 2), "Columbus Day"),
        (datetime.date(year, 11, 11), "Veterans' Day"),
        (nth_weekday(year, 11, THURSDAY, 4), "Thanksgiving Day"),
        (datetime.date(year, 12, 25), "Christmas Day"),
    ]
    if suffolk:
        days += [
            (datetime.date(year, 3, 17), "Evacuation Day (Suffolk County)"),
            (datetime.date(year, 6, 17), "Bunker Hill Day (Suffolk County)"),
        ]
    result = []
    for day, name in days:
        if day.weekday() == SUNDAY:
            day += datetime.timedelta(days=1)
            name = f"{name} (observed)"
        result.append((day, name))
    return sorted(result)
