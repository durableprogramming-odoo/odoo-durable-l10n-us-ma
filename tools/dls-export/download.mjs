// Download the two DLS Gateway "Local Options" adoption reports as xlsx.
//
// The Gateway's Excel export is a form POST tied to the report's server-side
// data cache, so it only works from a page the browser has loaded first. A
// plain curl of the export URL returns a redirect. This script opens each
// report in Chromium (Playwright), clicks its "Export to Excel" link and
// saves the file.
//
// Usage: node download.mjs OUT_DIR
// Needs CHROME=/path/to/chromium (default: `chromium` on PATH).
import { chromium } from "playwright";
import path from "node:path";

const outDir = process.argv[2] || ".";
const BASE = "https://dls-gw.dor.state.ma.us/reports/rdPage.aspx?rdReport=";
const REPORTS = [
  ["LocalOptions.Local_Options_Tax", "LocalOptionsMarijuanaMealsTax.xlsx"],
  ["LocalOptions.Room_Tax_Impact_Fee", "LocalOptionsRoomTaxImpactFee.xlsx"],
];

const browser = await chromium.launch({ executablePath: process.env.CHROME });
// The Gateway answers 403 to the default HeadlessChrome user agent.
const ctx = await browser.newContext({
  userAgent: "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36",
  acceptDownloads: true,
});
const page = await ctx.newPage();
for (const [report, filename] of REPORTS) {
  await page.goto(BASE + report, { waitUntil: "networkidle", timeout: 120000 });
  const asOf = (await page.locator("body").innerText()).match(/Data current as of\s+(\S+)/);
  const [download] = await Promise.all([
    page.waitForEvent("download", { timeout: 120000 }),
    page.click("#actExport"),
  ]);
  const target = path.join(outDir, filename);
  await download.saveAs(target);
  console.log(`${report}: saved ${target} (data current as of ${asOf ? asOf[1] : "?"})`);
}
await browser.close();
