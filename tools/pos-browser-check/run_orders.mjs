import { openPos } from "./pos.mjs";

// [name, products (clicked in order; repeats raise the quantity),
//  line discount % for the last line or null, expected tax, expected total]
// Expected values are worked out by hand from the rules (see README).
const cases = [
  ["A suit $200: tax on $25", ["Suit"], null, "1.56", "201.56"],
  ["B two $100 shirts: per article, no tax", ["Shirt", "Shirt"], null, "0.00", "200.00"],
  ["C three suits: 3 x $25 = $75", ["Suit", "Suit", "Suit"], null, "4.69", "604.69"],
  ["D coat $175.08: tax on $0.08", ["Coat"], null, "0.01", "175.09"],
  ["E suit, 10% off: tax on $5", ["Suit"], "10", "0.31", "180.31"],
  ["F Boston meal $10.01: 6.25% + 0.75%", ["Burger"], null, "0.71", "10.72"],
  ["G gadget $10 + suit", ["Gadget", "Suit"], null, "2.19", "212.19"],
];
const money = (s) => s.replace(/[^\d.-]/g, "");
const { browser, page } = await openPos();
let bad = 0;
for (const [name, products, discount, expTax, expTotal] of cases) {
  for (const p of products) {
    await page.locator(".product-list").getByText(p, { exact: true }).first().click();
    await page.waitForTimeout(400);
  }
  if (discount) {
    await page.locator(".numpad").getByRole("button", { name: /%/ }).first().click();
    for (const digit of discount) {
      await page.locator(".numpad").getByRole("button", { name: digit, exact: true }).first().click();
      await page.waitForTimeout(200);
    }
  }
  await page.waitForTimeout(800);
  const taxEl = page.locator("#order-widget-taxes .tax");
  const tax = (await taxEl.count()) ? money(await taxEl.innerText()) : "0.00";
  const total = money(await page.locator(".order-summary .total").innerText());
  const ok = tax === expTax && total === expTotal;
  if (!ok) bad++;
  console.log(`${ok ? "ok  " : "DIFF"} ${name}: receipt tax ${tax} total ${total} (expected ${expTax} / ${expTotal})`);
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/${name[0]}.png` });
  await page.getByRole("button", { name: /^Payment$/ }).first().click();
  await page.locator(".paymentmethods").getByText("Cash", { exact: true }).click();
  await page.waitForTimeout(500);
  await page.getByRole("button", { name: /Validate/ }).first().click();
  // "New Order" on Odoo 19, "Continue" on 20.
  const next = page.getByRole("button", { name: /^(New Order|Continue)$/ }).first();
  await next.waitFor({ timeout: 30000 });
  await next.click();
  await page.locator(".product-list").getByText("Suit", { exact: true }).first().waitFor();
}
console.log(`${bad} receipts differ from the expected amounts`);
await browser.close();
process.exit(bad ? 1 : 0);
