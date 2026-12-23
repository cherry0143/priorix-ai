import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "./helpers";

const PAGES = ["/", "/inbox", "/inbox?view=split", "/inbox/94", "/conversations", "/workflows", "/workflows?view=board", "/analyze", "/analytics", "/simulator", "/categories", "/settings", "/account"];
const SIZES = [[1920, 1080], [1440, 900], [1366, 768], [1280, 720], [1024, 768], [768, 1024], [390, 844]] as const;

for (const [width, height] of SIZES) test(`no page scrolls sideways at ${width}x${height}`, async ({ page }) => {
  await page.setViewportSize({ width, height });
  for (const path of PAGES) {
    await page.goto(path); await expect(page.locator("h1").first()).toBeVisible(); await page.waitForLoadState("networkidle");
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), path).toBeLessThanOrEqual(0);
  }
});
for (const colorScheme of ["light", "dark"] as const) test(`WCAG AA checks pass in ${colorScheme} mode`, async ({ page }) => {
  await page.emulateMedia({ colorScheme });
  for (const path of PAGES) {
    await page.goto(path); await expect(page.locator("h1").first()).toBeVisible(); await page.waitForLoadState("networkidle");
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    expect.soft(violations.map((v) => `${path} ${v.id}: ${v.nodes.slice(0, 3).map((n) => `${n.target} ${n.any[0]?.message ?? ""}`).join(" | ")}`), path).toEqual([]);
  }
});
