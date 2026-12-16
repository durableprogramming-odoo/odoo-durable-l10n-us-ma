# odoo-durable-l10n-us-ma

![Massachusetts for Odoo](docs/images/banner.jpg)

Massachusetts localization modules for Odoo Community 20.0, on Community core.
Massachusetts payroll is a separate Durable Programming product.

| Module | Depends on | What it does | License |
|---|---|---|---|
| `durable_l10n_us_ma` | `l10n_us_account`, `account_tax_python` | Sales, use, meals and room taxes; the $175 clothing rule; the 351 towns' local options; selling-location wizard; ST-9 and meals worksheets | LGPL-3 |
| `durable_l10n_us_ma_hr` | `hr_holidays` | Earned sick time type and accrual plans, PFML time type, MA legal holidays | LGPL-3 |
| `durable_l10n_us_ma_hr_attendance` | `durable_l10n_us_ma_hr`, `hr_holidays_attendance` (auto-installs) | Accrues earned sick time on attendance hours instead of scheduled hours | LGPL-3 |

User guide: [docs/user-guide.pdf](docs/user-guide.pdf).

No POS module is needed: the clothing rule is a formula tax, and Odoo's
`pos_account_tax_python` (auto-installed with POS and `account_tax_python`)
evaluates it in the browser. The browser check below confirms it.

![POS receipt at a Boston shop: $1.56 on a $200 suit, $1.70 state and $0.20 local meals tax on $27.25](docs/images/screens/pos-receipt.png)

## Taxes added to the US chart

| Tax | Rate | Return category | Notes |
|---|---|---|---|
| MA Sales 6.25% | 6.25% | Sales tax (ST-9) | |
| MA Sales 6.25% (clothing over $175) | formula | Sales tax, clothing | `max(price_unit - 175, 0) * quantity * 0.0625` |
| MA Sales Exempt 0% (resale, exempt buyer, nontaxable) | 0% | ST-9 line 2 | |
| MA Sales Exempt 0% (materials, tools, fuel; ST-12) | 0% | ST-9 line 3 | |
| MA Sales Exempt 0% (machinery, parts; ST-12) | 0% | ST-9 line 4 | |
| MA Use Tax 6.25% (self-assessed) | 6.25% | ST-9 line 8 | Purchase tax, +100% / -100%: the vendor total is unchanged |
| MA Meals 6.25% | 6.25% | Meals, state | Generic; the location's fiscal position replaces it |
| MA Meals Exempt 0% | 0% | Meals, exempt | Generic, replaced the same way |
| MA Rooms 5.7% | 5.7% | Rooms, state | Generic |
| MA Rooms 5.7% (short-term rental, impact fee) | 5.7% | Rooms, state | Generic, for rentals the town's impact fee covers |

Tax goes to three new accounts: 251210 MA Sales and Use Tax Payable, 251220 MA
Meals Tax Payable and 251230 MA Room Occupancy Excise Payable, so each return
ties to the ledger. Companies that already had the US chart get the taxes when
the module is installed (post-init hook).

The US chart already ships a generic "6.25%" tax as the MA default. It has no
return category, so sales taxed with it don't show on the worksheets. Use the
"MA Sales" taxes instead.

## The clothing rule

M.G.L. c.64H, s.6(k) exempts clothing "up to one hundred and seventy-five
dollars of the sales price on any article". Tax is due on the part of each
article above $175: a $200 suit owes 6.25% of $25, $1.56. The rule is per
article, never per bill, so two $100 shirts owe nothing. Athletic and
protective clothing is fully taxable; give it the ordinary 6.25% tax.

What `account_tax_python` 20.0 gives a formula (checked in its source):
`price_unit`, `quantity`, `base`, `product`, `uom`, plus `min` and `max`.

- `price_unit` is the unit price **after the line discount**
  (`_add_tax_details_in_base_line` passes `price_unit * (1 - discount/100)`).
  So a store discount lowers the price the $175 is measured against. That
  matches c.64H s.1, which leaves "cash discounts allowed and taken" out of
  the sales price. DOR has no worked example of a discounted article that we
  found, so that part is our reading of the statute.
- `quantity` is signed. A POS refund (negative quantity) gives negative tax.
  Invoice credit notes keep a positive quantity; Odoo reverses the sign.
- The formula result is the line's tax amount. With "round per line" it is
  rounded per line; with "round globally" per document, like any other tax.
- A global discount (a negative line) gives `max(negative - 175, 0) = 0`, so
  global discounts do not lower clothing tax. Use line discounts.

The tax's base on journal items is the whole price. The ST-9 worksheet puts
the part up to $175 on line 2: on invoices it recomputes the part above $175
from each line's price, discount and quantity; on POS session entries (which
group lines) it works it back from the tax as tax / 6.25%, which can be a few
cents off.

## Meals and rooms: per-town taxes

The local meals excise (0.75% where adopted) is owed where the vendor sells
the meal, not where the customer is (DOR, Guide to Sales Tax on Meals). Room
occupancy follows the property's town. Odoo picks fiscal positions by
customer address, so that can't work here. Instead:

1. **`durable.ma.municipality`** holds the 351 cities and towns (DOR codes
   001–351) with, for each local option, the rate in force, its effective
   date, and any pending rate and date: local meals, local rooms (up to 6%,
   6.5% in Boston), short-term rental community impact fee (up to 3%, and
   which rentals it covers), Cape Cod and Islands Water Protection Fund
   (2.75%, Barnstable County towns today), and the 2.75% Convention Center
   Financing fee (Boston, Cambridge, Chicopee, Springfield, West Springfield,
   Worcester; TIR 05-01).
2. **The MA Selling Location wizard** (Accounting > Configuration) takes a
   town and a date and creates a fiscal position "MA <town> (selling
   location)" plus per-town taxes. The fiscal position replaces:
   - MA Meals 6.25% with "MA Meals 6.25% (town)" and, if adopted,
     "MA Meals Local 0.75% (town)";
   - MA Rooms 5.7% with the town's state, local, convention center and Cape
     Cod taxes, and the short-term rental tax with those plus the impact fee.

   Every town gets its own state meals tax, even without a local option,
   because the MFB return asks for sales by location.

   In Odoo 20 a fiscal position drops a tax it doesn't map unless the tax
   has no fiscal position or lists that one. So the wizard also adds the
   location to the company's other domestic taxes (MA Sales, clothing,
   exempt, use), and they pass through unchanged. Taxes created later need
   the wizard run again, or the location added to their fiscal positions.

   ![The wizard previewing Cambridge's rates](docs/images/screens/location-wizard.png)
3. Use the fiscal position where the sale happens:
   - **POS:** in the POS settings turn on "Flexible Taxes" (`tax_regime_selection`),
     add the fiscal position and make it the default. Without
     `tax_regime_selection`, Odoo clears the POS's fiscal positions on save.
   - **Invoices:** pick the fiscal position on the invoice. The US "Domestic"
     position is auto-applied by customer address, so this is a manual step.

Running the wizard again reuses the taxes whose rate hasn't changed. When a
town's rate changes (a pending rate reaches its date), the old tax is
archived, so its history stays, and a new one takes its place.

Meals state (6.25%) and local (0.75%) are two taxes on two lines, each rounded
on its own, so the total can differ by a cent either way from 7% rounded once
($2.20: 0.14 + 0.02 vs 0.15; $27.25: 1.70 + 0.20 vs 1.91). See "State and local
meals tax on receipts" below.

### Municipal data

`durable_l10n_us_ma/data/durable.ma.municipality.csv` is generated from two
DLS Gateway exports, committed under `tools/dls-export/source/`, by
`tools/dls-export/build_municipalities.py`. The Gateway's Excel export only
works from a page loaded in a browser, so `tools/dls-export/download.mjs`
fetches it with Playwright. Retrieval date, URLs, hashes and the refresh
steps are in `tools/dls-export/SOURCES.md`. Data as of 2026-12-15: 272 towns
with the local meals excise, 238 with a local room rate (plus Warwick from
2027-01-01), 47 with the short-term rental impact fee, 15 in the Cape Cod
fund.

## Return worksheets

Both are under Accounting > Reporting, print to PDF, and compare the return
with the tax actually posted.

**ST-9 (sales and use).** Lines 1–16 follow DOR's ST-9 instructions
(https://www.mass.gov/info-details/form-st-9-instructions-sales-and-use-tax-return).
Lines 11 (tobacco credit), 13 (advance payments) and 15 (advance payment
penalty) aren't in Odoo; you type them in and lines 12, 14 and 16 follow.

![ST-9 worksheet for November 2026](docs/images/screens/st9-worksheet.png)

**Meals (MFB, by location).** One row per town, with columns 1–6 of the
ST-MAB-4. **Unverified:** since the July 2024 period meals tax is filed on
the "Meals, Food and Beverage" (MFB) account, one return with a section per
location, but DOR's line instructions only cover the older ST-MAB-4. We
assume each MFB location section asks for the same figures. The form and PDF
say so. Lines 1a and 1b (cash vs credit sales) are not split. Meals taxed
with the generic tax (no location) get their own row and a warning.

## Earned sick time (`durable_l10n_us_ma_hr`)

M.G.L. c.149, s.148C and 940 CMR 33.00:

- **MA Earned Sick Time** time type (Time Off > Configuration > Time
  Types), in hours, usable from the 90th
  calendar day after the first contract date, in steps of at least one hour
  (two checks this module adds to `hr.leave`).
- **Accrual plan "1 hour per 30 worked"**: 0.03334 hours per hour, capped at
  40 hours a year, up to 40 hours carried over on January 1. Odoo stores the
  rate with 5 decimals; 1/30 would round to 0.03333 and fall 0.01% short, so
  0.03334 errs toward the employee. Unpaid time off doesn't accrue.
- **Accrual plan "40 hours front-loaded"** (33.07(4)): 40 hours each
  January 1, nothing carried over.
- **MA Paid Family and Medical Leave (PFML)**: unpaid in Odoo (the state
  pays the benefit; Pay Rate 0%), no allocation needed.
- Paid or unpaid sick time depends on headcount (paid at an average of 11 or
  more employees, 33.04(1)). For unpaid sick time, set the time type's Pay
  Rate (Payroll tab) to 0%.

**What hr_holidays counts as "worked".** Tested, not assumed:

- With `hr_holidays` alone, the hourly accrual counts the **hours on the
  employee's working schedule**, minus time off not eligible for accrual.
  An employee with no attendance at all still accrues: 4 weeks of a 40-hour
  schedule gave 160 × 0.03334 hours. Work entries are not read.
- `hr_holidays_attendance` (auto-installed with Attendances) adds a
  "Per Hour Worked" frequency that counts checked-in hours. With
  `durable_l10n_us_ma_hr_attendance` installed the plan switches to it: 6
  checked-in hours in a 40-hour scheduled week gave 6 × 0.03334.
- That frequency leaves out overtime that has not been approved. The
  regulation counts overtime (33.03(4)), so approve overtime or turn approval
  off.

So without Attendances, accrual is right only for people who work their
schedule. That is also how 33.03(6) treats exempt employees (assumed 40
hours a week), but not hourly staff whose hours vary.

**Front-loading and mid-year hires.** An allocation entered before its start
date (e.g. in December for January 1) gets its 40 hours from the daily cron
on that date. One created on its own start date, as for a mid-year hire, gets
a share of the 40 hours prorated on the days left in the year on the next
cron run (20.16 hours from July 1: 184 of 365 days), then 40 hours each
January 1. That share can be less than the 1-per-30 plan would accrue for a
full-time hire (about 35 hours from July to December), so for new hires the
1-per-30 plan or a regular allocation for the first partial year is the
safe choice.

## Holidays

Time Off > Configuration > Massachusetts Holidays
adds a year's legal holidays (M.G.L. c.4, s.7; the Secretary of the
Commonwealth's list): New Year's Day, MLK Day, Washington's Birthday,
Patriots' Day (third Monday in April), Memorial Day, Juneteenth, Independence
Day, Labor Day, Columbus Day, Veterans' Day, Thanksgiving, Christmas. A
Sunday holiday is observed on Monday. "Suffolk County" adds Evacuation Day
(March 17) and Bunker Hill Day (June 17); applying the Sunday rule to those
two is our reading. Days that already have a holiday, under any name,
are skipped, so running it twice adds nothing.

Odoo 20 adds the US federal holidays to US companies on its own (a monthly
cron, or Load Public Holidays). Two holidays can't overlap for the same
working hours, so the wizard skips the days that already have one, as
Odoo's loader does: with the federal list in place, a year adds Patriots'
Day (and the Suffolk days when asked), and Saturday holidays keep the
federal Friday substitute that Massachusetts doesn't observe.

## Testing

The commands below assume Durable Programming's development workspace, where each
product folder sits next to a `distributions/` folder with a docker wrapper for Odoo.
With a plain Odoo 20 install, put this folder on the addons path and run
`odoo-bin -d test_db -i durable_l10n_us_ma,durable_l10n_us_ma_hr,durable_l10n_us_ma_hr_attendance --test-enable --stop-after-init`.

```bash
cd ../../distributions
export ODOO_HTTP_PORT=8029 MAILPIT_HTTP_PORT=8129 DEBUGPY_PORT=5629
SHARED_ADDONS=../products/odoo-durable-l10n-us-ma ./odoo -n ma test 20 \
  durable_l10n_us_ma,durable_l10n_us_ma_hr,durable_l10n_us_ma_hr_attendance

# End to end in a real browser: starts a separate "ma" docker stack on its
# own ports, builds a fresh MA POS database with a Boston location, rings up
# seven orders from a host Chromium (Playwright), checks each receipt, closes
# the session, checks the posted entry and both worksheets, then opens the
# meals worksheet and the location wizard in the back office. -n sets the
# instance name; the ports come from the variables exported above.
../products/odoo-durable-l10n-us-ma/tools/pos-browser-check/run.sh -n ma 20
```

The pure-Python rules (`durable_l10n_us_ma/lib`, `durable_l10n_us_ma_hr/lib`)
have their own tests at the boundaries: $175.00, $175.01, $175.08, quantity
above 1, discounts, refunds, effective and pending dates, the 90th day, and
holidays on Sundays.

## Not covered

- **The August sales tax holiday.** Odoo's tax computation (Python and POS)
  doesn't know the document date, and fiscal positions have no date range.
  Doing it properly needs overrides on both sides; switching a fiscal
  position by hand for the weekend is possible but error-prone. The dates are
  also set each year. Left out.
- Room occupancy return worksheet (the taxes and categories are there).
- Meals sold tax-included (allowed for alcohol-only sales) has no tax.
- Lines 1a/1b of the meals return, and the MFB Excel upload file: its layout
  isn't published where we could find it.
- POS refunds were checked in unit tests and on invoices, not in the browser.

## State and local meals tax on receipts

TIR 09-13 (G.L. c. 64L, s. 5): the state and local meals taxes "may, but are not
required to be, shown as separate line items. If the state and local tax are
combined, the sales check should describe that line as 'state and local tax,' or
the menu should contain a notation that state tax of 6.25% and local tax of .75%,
totaling 7% are added". The local option taxes therefore get their own tax group,
"MA Local Meals Tax", so invoices and POS receipts show two lines, each rounded to
the cent: a $27.25 check shows $1.70 and $0.20. Neither TIR 09-13 nor DOR's
meals tax guide says how to round; separate rounding matches what the customer
sees and how the return figures each tax on gross receipts (c. 64L, s. 2).

## Open questions

1. MFB return lines: confirm against the MassTaxConnect screens.
2. Discounts and the $175 threshold: confirm with DOR (830 CMR 64H.6.?
   wasn't reachable).

## Sources

- Clothing: M.G.L. c.64H, s.6(k) and s.1 ("sales price"):
  https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter64H/Section6,
  https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter64H/Section1;
  DOR sales and use tax guide (the $200 suit): https://www.mass.gov/guides/sales-and-use-tax
- ST-9: https://www.mass.gov/info-details/form-st-9-instructions-sales-and-use-tax-return
- Meals (6.25%, 0.75% local, vendor location, MFB):
  https://www.mass.gov/guides/sales-tax-on-meals;
  ST-MAB-4: https://www.mass.gov/info-details/form-st-mab-4-instructions-sales-tax-on-meals-return
- Rooms (5.7%, local up to 6%/6.5%, convention center 2.75%, Cape Cod 2.75%,
  impact fee up to 3%): https://www.mass.gov/info-details/room-occupancy-excise-tax
- Local options: DLS Municipal Databank, see `tools/dls-export/SOURCES.md`;
  https://www.mass.gov/info-details/local-options-data-and-reporting
- Earned sick time: https://www.mass.gov/info-details/mass-general-laws-c149-ss-148c,
  https://www.mass.gov/doc/earned-sick-time-regulations-940-cmr-3300-et-seq/download
- Holidays: https://www.sec.state.ma.us/divisions/cis/legal-holidays.htm

mass.gov blocks scripts (403 to curl); the pages were read with a host
browser on 2026-12-15.
