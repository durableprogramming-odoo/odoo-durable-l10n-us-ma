// Back-office screens in a real browser: the meals worksheet shows the
// Boston row from the POS orders, and the location wizard previews
// Cambridge's rates. Run after run_orders.mjs and close_session.py.
import { chromium } from "playwright";

const base = `http://localhost:${process.env.PORT || 8029}`;
const browser = await chromium.launch({ executablePath: process.env.CHROME });
const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });
page.on("pageerror", (e) => console.log("PAGEERROR", e.message));
await page.goto(`${base}/web/login?db=${process.env.DB || "mapos_check"}`);
await page.fill("input[name=login]", "admin");
await page.fill("input[name=password]", "admin");
await page.click("button[type=submit]");
await page.waitForURL(/\/odoo/);
let bad = 0;
const check = (ok, msg) => { if (!ok) bad++; console.log(`${ok ? "ok  " : "DIFF"} ${msg}`); };

// Meals worksheet for today: default period is last month, so set dates.
await page.goto(`${base}/odoo/action-durable_l10n_us_ma.durable_ma_meals_worksheet_action`);
const dialog = page.locator(".modal-dialog");
await dialog.waitFor();
const today = new Date().toLocaleDateString("en-US", { month: "2-digit", day: "2-digit", year: "numeric" });
// Odoo 19 shows a date field as a button until it is clicked.
for (const name of ["date_from", "date_to"]) {
  const field = dialog.locator(`div[name=${name}]`);
  if (!(await field.locator("input").count())) await field.locator("button").click();
  const input = field.locator("input");
  await input.fill(today);
  await input.press("Enter");
  await dialog.locator(".modal-title").click();  // close the date picker
  await page.waitForTimeout(500);
}
await page.waitForTimeout(1500);
const rows = await dialog.locator("div[name=line_ids] tbody tr.o_data_row").allInnerTexts();
check(rows.some((r) => r.includes("Boston") && r.includes("10.01") && r.includes("0.71")),
  `meals worksheet shows Boston: ${JSON.stringify(rows)}`);
check(await dialog.getByText("Unverified line numbers").count() > 0, "meals worksheet shows the unverified-lines warning");
if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/meals-worksheet.png` });
await dialog.locator("footer").getByRole("button", { name: "Close" }).click();

// Location wizard preview for Cambridge.
await page.goto(`${base}/odoo/action-durable_l10n_us_ma.durable_ma_location_wizard_action`);
await dialog.waitFor();
const town = dialog.locator("div[name=municipality_id] input");
await town.fill("Cambridge");
await page.locator(".o-autocomplete--dropdown-menu").getByText("Cambridge (049)").click();
await page.waitForTimeout(1000);
const preview = await dialog.locator("div[name=preview]").innerText();
check(preview.includes("convention center") && preview.includes("2.75%") && preview.includes("6%"),
  `location wizard preview for Cambridge: ${preview.replace(/\s+/g, " ")}`);
if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/location-wizard.png` });

await browser.close();
console.log(`${bad} back-office checks failed`);
process.exit(bad ? 1 : 0);
