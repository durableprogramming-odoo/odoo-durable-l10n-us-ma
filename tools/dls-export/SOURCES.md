# Municipal local option data: sources

`durable_l10n_us_ma/data/durable.ma.municipality.csv` is generated from the two
files in `source/`. Both are the "Export to Excel" output of reports in the
Massachusetts Division of Local Services (DLS) Gateway, Municipal Databank.

| File | Report | URL |
|---|---|---|
| `source/LocalOptionsMarijuanaMealsTax.xlsx` | Local Tax Options: Meals and Recreational Marijuana Taxes | https://dls-gw.dor.state.ma.us/reports/rdPage.aspx?rdReport=LocalOptions.Local_Options_Tax |
| `source/LocalOptionsRoomTaxImpactFee.xlsx` | Local Tax Options: Room Occupancy Tax and Short-term Rental Community Impact Fee | https://dls-gw.dor.state.ma.us/reports/rdPage.aspx?rdReport=LocalOptions.Room_Tax_Impact_Fee |

- Retrieved: 2026-12-15, with `download.mjs` (Playwright, Chromium on the host).
- Both reports showed "Data current as of 12/15/2026".
- Both reports are linked from https://www.mass.gov/info-details/local-options-data-and-reporting
  ("Local Adoption of Meals Excise and Recreational Marijuana Excise" and
  "Local Adoption Room Occupancy and Community Impact Fee").
- SHA-256:
  - `LocalOptionsMarijuanaMealsTax.xlsx`: `8fbefa0448101825a9ae3e39038ada2a75ade589a216054934d1f2135a2509b4`
  - `LocalOptionsRoomTaxImpactFee.xlsx`: `e6c38aea42a7ba8c60c157ebb28727f308f2da6a8908e183e8bd491e28c85307`

The research notes pointed at a third report, `Local_Option_Meals_Rooms`. That
one holds monthly distributions to towns (dollar amounts), not adoption dates
or rates, so it isn't used.

## What comes from where

- Meals local option rate and effective date, and any pending rate and date:
  the meals report.
- Local room occupancy rate and date, pending rate and date, short-term rental
  community impact fee (rate, date, and whether it covers professionally
  managed units and 2–3 family owner-occupied homes), and the Cape Cod and
  Islands Water Protection Fund excise (rate, date): the rooms report.
- The Convention Center Financing fee is not a local vote, so it isn't in
  either report. The six cities (Boston, Cambridge, Chicopee, Springfield,
  West Springfield, Worcester) are listed in `build_municipalities.py`, from
  https://www.mass.gov/info-details/room-occupancy-excise-tax (TIR 05-01).
- The meals report also lists Devens (code 840), a regional enterprise zone.
  It is skipped; the table holds the 351 cities and towns (codes 001–351).

## Refreshing

```bash
cd tools/dls-export
npm install            # Playwright 1.57
CHROME="$(readlink -f "$(command -v chromium)")" node download.mjs source
python3 -I build_municipalities.py
```

Then update the retrieval date and hashes above, review the CSV diff, and
upgrade `durable_l10n_us_ma`. Re-run the location wizard for any selling
location whose town changed a rate; it adds the new taxes and moves the
fiscal position to them. Towns usually change on the first day of a quarter.
