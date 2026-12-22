import { ACCOUNT, API, expect, test } from "./helpers";

test.use({ storageState: { cookies: [], origins: [] }, allow: [/401/] });

test("a wrong password is refused, and signing out locks the workspace", async ({ page }) => {
  await page.goto("/signup"); await expect(page).toHaveURL(/\/login$/); // sign-up closes once an account exists
  await page.getByLabel("Email").fill(ACCOUNT.email); await page.getByLabel("Password").fill("not the password"); await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toHaveText("The email address or password is not correct");
  await page.getByLabel("Password").fill(ACCOUNT.password); await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: `Account: ${ACCOUNT.email}` }).click(); await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  expect((await page.request.get(`${API}/emails`)).status()).toBe(401);
  await page.goto("/inbox"); await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});
