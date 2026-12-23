import AxeBuilder from "@axe-core/playwright";
import { ACCOUNT, API, expect, test } from "./helpers";

test.use({ storageState: { cookies: [], origins: [] }, allow: [/401/] });

test("a wrong password is refused, and signing out locks the workspace", async ({ page }) => {
  await page.goto("/signup"); await expect(page).toHaveURL(/\/login$/); // sign-up closes once an account exists
  await page.getByLabel("Email").fill(ACCOUNT.email); await page.getByLabel("Password", { exact: true }).fill("not the password"); await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toHaveText("The email address or password is not correct");
  await page.getByLabel("Password", { exact: true }).fill(ACCOUNT.password); await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: `Account: ${ACCOUNT.email}` }).click(); await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  expect((await page.request.get(`${API}/emails`)).status()).toBe(401);
  await page.goto("/inbox"); await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});
test("the sign-in page is accessible, fits every screen, and hides the password again", async ({ page }) => {
  for (const colorScheme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" }); await page.goto("/login"); await expect(page.getByLabel("Email")).toBeVisible();
    await page.waitForTimeout(700); expect((await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze()).violations).toEqual([]);
  }
  for (const [width, height] of [[1440, 900], [1024, 600], [390, 844], [320, 568]] as const) { await page.setViewportSize({ width, height }); expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${width}`).toBeLessThanOrEqual(0); }
  const password = page.getByLabel("Password", { exact: true }); await password.fill("secret words"); await page.getByRole("button", { name: "Show password" }).click(); await expect(password).toHaveAttribute("type", "text");
  await expect(password).toBeFocused(); await page.getByRole("button", { name: "Hide password" }).click(); await expect(password).toHaveAttribute("type", "password"); await expect(password).toHaveValue("secret words");
});
