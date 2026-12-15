#!/usr/bin/env python3
"""Build durable_l10n_us_ma/data/durable.ma.municipality.csv from the two DLS
Gateway "Local Options" exports in source/.

Standard library only (the xlsx files are read as zipped XML), so it runs on
any host without openpyxl. Usage:

    python3 -I tools/dls-export/build_municipalities.py

See SOURCES.md for where the files come from and how to refresh them.
"""

import csv
import datetime
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "source"
OUT = HERE.parent.parent / "durable_l10n_us_ma" / "data" / "durable.ma.municipality.csv"
MEALS = SOURCE / "LocalOptionsMarijuanaMealsTax.xlsx"
ROOMS = SOURCE / "LocalOptionsRoomTaxImpactFee.xlsx"

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

# The 2.75% Convention Center Financing fee is set by statute for six cities,
# not by local vote, so it isn't in the DLS reports. List from
# https://www.mass.gov/info-details/room-occupancy-excise-tax (TIR 05-01).
CONVENTION_CENTER_CITIES = {
    "Boston", "Cambridge", "Chicopee", "Springfield", "West Springfield", "Worcester",
}


def read_xlsx(path):
    """Return the first sheet as a list of rows (lists of cell values).

    Strings come back as str, numbers as float. Empty cells are None.
    """
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t")))
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in sheet.find("m:sheetData", NS).findall("m:row", NS):
        values = {}
        for c in row.findall("m:c", NS):
            col = re.match(r"[A-Z]+", c.get("r")).group(0)
            idx = 0
            for ch in col:
                idx = idx * 26 + ord(ch) - 64
            v = c.find("m:v", NS)
            if v is None:
                val = None
            elif c.get("t") == "s":
                val = shared[int(v.text)].strip() or None
            else:
                val = float(v.text)
            values[idx - 1] = val
        width = max(values) + 1 if values else 0
        rows.append([values.get(i) for i in range(width)])
    return rows


def as_dicts(rows):
    header = rows[0]
    return [dict(zip(header, r + [None] * (len(header) - len(r)))) for r in rows[1:]]


def excel_date(value):
    """Excel serial day number to ISO date (1900 date system)."""
    if value in (None, ""):
        return ""
    return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(value))).isoformat()


def percent(value):
    """0.0075 -> '0.75'. Rates are stored in percent, as Odoo taxes are."""
    if value in (None, ""):
        return ""
    return f"{round(float(value) * 100, 4):g}"


def yes(value):
    return "True" if (value or "").strip().upper() == "Y" else "False"


def build():
    meals = {r["DOR Code"]: r for r in as_dicts(read_xlsx(MEALS)) if r.get("DOR Code")}
    rooms = {r["DOR Code"]: r for r in as_dicts(read_xlsx(ROOMS)) if r.get("DOR Code")}
    codes = sorted(set(meals) | set(rooms))
    out = []
    for code in codes:
        m, r = meals.get(code, {}), rooms.get(code, {})
        name = m.get("Municipality") or r.get("Municipality")
        # The meals report also lists Devens (840), a regional enterprise
        # zone, not one of the 351 cities and towns (DOR codes 001-351).
        if not (re.fullmatch(r"\d{3}", code) and 1 <= int(code) <= 351):
            print(f"skipping row {code!r} ({name}): not a municipality", file=sys.stderr)
            continue
        out.append({
            "id": f"municipality_{code}",
            "dor_code": code,
            "name": name,
            "meals_rate": percent(m.get("Meals Tax Rate")),
            "meals_date": excel_date(m.get("Meals Tax Effective Date")),
            "meals_pending_rate": percent(m.get("Pending Meals Tax Rate")),
            "meals_pending_date": excel_date(m.get("Pending Meals Tax Effective Date")),
            "rooms_rate": percent(r.get("Current Rooms Tax Rate")),
            "rooms_date": excel_date(r.get("Current Rooms Tax Effective Date")),
            "rooms_pending_rate": percent(r.get("Pending Rooms Tax Rate")),
            "rooms_pending_date": excel_date(r.get("Pending Rooms Tax Effective Date")),
            "impact_fee_rate": percent(r.get("Short-term Rental Community Impact Fee Rate")),
            "impact_fee_date": excel_date(r.get("Short-term Rental Community Impact Fee Effective Date")),
            "impact_fee_professionally_managed": yes(r.get("Short-term Rental Professionally Managed Option")),
            "impact_fee_two_three_family": yes(r.get("Short-term Rental included within 2-3 Family Home")),
            "cape_fund_rate": percent(r.get("Cape & Islands Water Protection Fund Tax Rate")),
            "cape_fund_date": excel_date(r.get("Cape & Islands Water Protection Fund Effective Date")),
            "convention_center_fee": "True" if name in CONVENTION_CENTER_CITIES else "False",
        })
    missing = CONVENTION_CENTER_CITIES - {row["name"] for row in out}
    if missing:
        sys.exit(f"convention center cities not found: {sorted(missing)}")
    if len(out) != 351:
        sys.exit(f"expected 351 municipalities, got {len(out)}")
    with OUT.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(out)
    print(f"wrote {len(out)} municipalities to {OUT}")


if __name__ == "__main__":
    build()
