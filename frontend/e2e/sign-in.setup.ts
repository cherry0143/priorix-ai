// Signs in through the real page once; the other tests start with this cookie.
import { ACCOUNT, expect, test } from "./helpers";

test("sign in", async ({ page }) => {
  await page.goto("/inbox?priority=HIGH"); await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.getByLabel("Email").fill(ACCOUNT.email); await page.getByLabel("Password", { exact: true }).fill(ACCOUNT.password); await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText(/of \d+ emails/)).toBeVisible(); await expect(page).toHaveURL(/\/inbox\?priority=HIGH$/);
  await page.context().storageState({ path: ".e2e/signed-in.json" });
});
