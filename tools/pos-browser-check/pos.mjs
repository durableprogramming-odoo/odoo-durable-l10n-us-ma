import { chromium } from "playwright";

export async function openPos() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME });
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
  page.on("pageerror", (e) => console.log("PAGEERROR", e.message));
  page.on("console", (m) => { if (m.type() === "error") console.log("CONSOLE", m.text()); });
  await page.goto(`http://localhost:${process.env.PORT || 8029}/web/login?db=${process.env.DB || "mapos_check"}`);
  await page.fill("input[name=login]", "admin");
  await page.fill("input[name=password]", "admin");
  await page.click("button[type=submit]");
  await page.waitForURL(/\/odoo/);
  await page.goto(`http://localhost:${process.env.PORT || 8029}/pos/ui?config_id=${process.env.CONFIG_ID || 1}`);
  const tile = page.getByText("Open Register", { exact: true });
  const product = page.getByText("Suit", { exact: true });
  await Promise.race([tile.first().waitFor({ timeout: 60000 }), product.first().waitFor({ timeout: 60000 })]);
  if (await tile.count()) {
    await tile.first().click();
    const confirm = page.locator(".modal").getByRole("button", { name: "Open Register" });
    await Promise.race([confirm.waitFor({ timeout: 30000 }), product.first().waitFor({ timeout: 30000 })]);
    if (await confirm.count()) {
      await confirm.click();
      await confirm.waitFor({ state: "detached", timeout: 30000 });
    }
  }
  await product.first().waitFor({ timeout: 30000 });
  return { browser, page };
}
