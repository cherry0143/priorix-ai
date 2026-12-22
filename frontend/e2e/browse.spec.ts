import { API, expect, test } from "./helpers";

test("dashboard numbers equal the backend's and lead to filtered views", async ({ page, request }) => {
  const data = await (await request.get(`${API}/dashboard`)).json();
  await page.goto("/"); await expect(page.getByRole("link", { name: /Total emails/ })).toContainText(String(data.total_emails));
  await page.getByRole("link", { name: /^Critical unresolved/ }).click();
  await expect(page).toHaveURL(/priority=CRITICAL&case=open/); await expect(page.getByText(`${data.critical_unresolved} emails match the current filters`)).toBeVisible();
});
test("inbox pages, searches, filters and keeps its state when returning", async ({ page }) => {
  await page.goto("/inbox"); await expect(page.getByText("1–20 of 300 emails")).toBeVisible(); expect(await page.locator("tbody tr").count()).toBe(20);
  await page.getByRole("button", { name: "Next" }).click(); await expect(page.getByText("21–40 of 300 emails")).toBeVisible();
  await page.getByRole("searchbox", { name: "Search emails" }).fill("refund"); await expect(page).toHaveURL(/q=refund/); await expect(page.getByText(/emails match/)).toBeVisible();
  await page.getByRole("button", { name: "Medium", exact: true }).click(); await expect(page).toHaveURL(/q=refund&priority=MEDIUM/);
  await page.reload(); await expect(page.getByRole("searchbox", { name: "Search emails" })).toHaveValue("refund");
  await page.locator("tbody tr").first().click(); await expect(page.getByRole("heading", { name: "Why this priority?" })).toBeVisible();
  await page.getByRole("link", { name: "Inbox", exact: true }).click(); await expect(page).toHaveURL(/\/inbox\?q=refund&priority=MEDIUM/);
});
test("overdue emails and tasks match the backend's counts", async ({ page, request }) => {
  const { deadlines } = await (await request.get(`${API}/dashboard`)).json(); expect(deadlines.overdue).toBeGreaterThan(0);
  await page.goto("/"); await page.getByRole("link", { name: /^Approaching deadlines/ }).click(); await expect(page.getByText(`${deadlines.overdue} emails match the current filters`)).toBeVisible();
  for (const row of await page.locator("tbody tr").all()) await expect(row).toContainText("overdue");
  const tasks = await (await request.get(`${API}/workflows?deadline_status=overdue&search=GST`)).json();
  await page.goto("/workflows?due=overdue"); await page.getByRole("searchbox", { name: "Search tasks" }).fill("GST"); await expect(page).toHaveURL(/q=GST/); await expect(page.locator("tbody tr")).toHaveCount(tasks.total);
});
test("next and previous follow the list the email came from", async ({ page, request }) => {
  const { items } = await (await request.get(`${API}/emails?sort=priority&order=desc&page=1&page_size=21`)).json();
  await page.goto(`/inbox/${items[19].id}?list=${encodeURIComponent("sort=priority")}`); await expect(page.getByText("20 of 300")).toBeVisible();
  await page.getByRole("link", { name: "Next email" }).click(); await expect(page).toHaveURL(new RegExp(`/inbox/${items[20].id}\\?`)); await expect(page.getByText("21 of 300")).toBeVisible();
  await page.getByRole("link", { name: "Previous email" }).click(); await expect(page).toHaveURL(new RegExp(`/inbox/${items[19].id}\\?`));
});
test("review explains the score with evidence from the email", async ({ page, request }) => {
  const { items } = await (await request.get(`${API}/emails?priority=CRITICAL&search=production&page_size=1`)).json(), review = await (await request.get(`${API}/emails/${items[0].id}`)).json();
  await page.goto(`/inbox/${items[0].id}`); await expect(page.getByRole("img", { name: `Priority score ${Math.round(review.current_priority.score)} of 100, Critical` })).toBeVisible();
  await expect(page.getByRole("region", { name: "Decision summary" })).toContainText(review.workflows[0].recommended_action);
  await page.getByRole("button", { name: /^Business impact/ }).click(); await expect(page.locator("mark[data-focus]").first()).toBeVisible();
  expect((await page.locator("mark[data-focus]").allTextContents()).join("")).toContain(review.prediction.priority.factors.business_impact.evidence[0].phrase);
  await page.getByRole("switch", { name: "Include Business impact" }).click(); await expect(page.getByText(/the level changes from Critical to/)).toBeVisible();
});
test("review shows extracted entities and opens the conversation", async ({ page }) => {
  await page.goto("/conversations"); await page.getByRole("link", { name: /Full and final settlement/ }).click(); await expect(page.getByRole("heading", { name: "Full and final settlement" })).toBeVisible();
  const timeline = page.getByRole("list", { name: "Case timeline" }); await expect(timeline.getByRole("button", { name: "Show full email" })).toHaveCount(5);
  await timeline.getByRole("button", { name: "Show full email" }).first().click(); await expect(timeline.getByText("EMP-")).toBeVisible();
  await timeline.getByRole("link", { name: "Open review" }).first().click(); await expect(page.getByRole("button", { name: /Copy EMP-/ })).toBeVisible();
  await page.getByRole("link", { name: /View full conversation/ }).click(); await expect(page).toHaveURL(/\/conversations\/\d+/);
});
test("analytics shows measured values and the confusion matrix", async ({ page, request }) => {
  const matrix = await (await request.get(`${API}/analytics/confusion-matrix`)).json();
  await page.goto("/analytics"); await expect(page.getByText("35.1%").first()).toBeVisible(); await page.getByRole("tab", { name: "Counts" }).click();
  await expect(page.getByRole("row", { name: /^Billing & Payments/ }).getByRole("cell").first()).toHaveText(String(matrix.matrix[0][0])); await expect(page.getByText("Results do not demonstrate real-world accuracy")).toBeVisible();
});
test("command palette finds emails, and shortcuts stay out of inputs", async ({ page }) => {
  await page.goto("/"); await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible(); await page.keyboard.press("ControlOrMeta+k"); await page.getByPlaceholder(/Search emails by subject/).fill("Production server"); await page.getByRole("option", { name: /Production server/ }).first().click(); await expect(page).toHaveURL(/\/inbox\/\d+/);
  await page.goto("/inbox"); await page.getByRole("searchbox", { name: "Search emails" }).fill("jk"); await expect(page).toHaveURL(/q=jk/);
});
test("theme choice survives a reload, and no email data is stored", async ({ page }) => {
  await page.goto("/settings"); await page.getByRole("tab", { name: "Dark" }).click(); await page.reload(); await expect(page.locator("html")).toHaveClass(/dark/); await page.goto("/inbox/94"); await expect(page.locator("h1")).toBeVisible();
  expect(await page.evaluate(() => JSON.stringify({ ...localStorage }))).not.toContain("@");
});
test("mobile navigation opens as a drawer", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 }); await page.goto("/"); await page.getByRole("button", { name: "Open navigation" }).click(); await page.getByRole("dialog").getByRole("link", { name: "Workflows" }).click();
  await expect(page).toHaveURL(/workflows/); await expect(page.getByRole("dialog")).toHaveCount(0);
});
test.describe("without a backend", () => {
  test.use({ allow: [/ERR_/] });
  test("the app explains what is wrong and recovers", async ({ page }) => {
    await page.route("http://localhost:8099/**", (route) => route.abort()); await page.goto("/inbox"); await expect(page.getByText("Backend unavailable")).toBeVisible({ timeout: 15_000 }); await expect(page.getByText("Backend offline")).toBeVisible();
    await page.unroute("http://localhost:8099/**"); await page.getByRole("button", { name: "Try again" }).click(); await expect(page.getByText("1–20 of 300 emails")).toBeVisible();
  });
});
