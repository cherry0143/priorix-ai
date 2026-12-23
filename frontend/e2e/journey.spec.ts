// Everything here writes to the throwaway database.
import { API, expect, test } from "./helpers";

test.describe.configure({ mode: "serial" });
const load = async (page: import("@playwright/test").Page, example: string) => { await page.goto("/analyze"); await page.getByRole("button", { name: example, exact: true }).click(); };
const results = (page: import("@playwright/test").Page) => page.getByRole("region", { name: "Analysis results" });

test("a hidden outage is analyzed by the backend and can be reviewed", async ({ page }) => {
  await load(page, "Hidden production outage"); await expect(results(page).getByText("Analyzed without saving.")).toBeVisible(); await page.getByRole("switch", { name: "Save to inbox" }).click(); await page.getByRole("button", { name: "Analyze email" }).click(); await expect(results(page).getByText(/Analyzed by the backend in/)).toBeVisible(); await expect(results(page).getByText("without any urgent wording")).toBeVisible();
  await results(page).getByRole("link", { name: "Open full review" }).click(); await expect(page.getByRole("img", { name: /of 100, Critical/ })).toBeVisible();
});
test("promotional urgency stays low and three requests give three tasks", async ({ page }) => {
  await load(page, "Promotional fake urgency"); await expect(results(page).getByRole("img", { name: /of 100, Low/ })).toBeVisible();
  await load(page, "Multiple requested actions"); await expect(results(page).getByText("Classified", { exact: true })).toHaveCount(3);
});
test("analyzing without saving stores nothing", async ({ page, request }) => {
  const count = async () => (await (await request.get(`${API}/emails?page_size=1`)).json()).total, before = await count();
  await page.goto("/analyze"); await page.getByRole("button", { name: "Financial deadline", exact: true }).click();
  await expect(results(page).getByText("Analyzed without saving.")).toBeVisible(); await expect(results(page).getByRole("link", { name: "Open full review" })).toHaveCount(0); expect(await count()).toBe(before);
});
test("a short follow-up joins its real conversation", async ({ page }) => {
  await page.goto("/conversations"); await page.getByRole("link", { name: /Delivery of steel racks/ }).click(); await page.getByRole("button", { name: "Analyze a follow-up" }).click();
  await page.getByLabel("Message", { exact: true }).fill("Hello?"); await page.getByRole("button", { name: "Analyze email" }).click();
  await expect(results(page).getByText("Confirmed part of this thread")).toBeVisible(); await expect(results(page).getByRole("meter", { name: "Follow-ups: 15 of 15 points" })).toBeVisible();
});
test("a new category is used by the next email without retraining", async ({ page }) => {
  await page.goto("/categories"); await page.getByRole("button", { name: "Create category" }).click(); const form = page.getByRole("dialog");
  await form.getByLabel("Name").fill("Travel Desk"); await form.getByLabel("Description").fill("Flight, hotel and cab bookings for employees"); await form.getByLabel("Example phrases").fill("Please book a flight to Pune for the client visit"); await form.getByLabel("Department").fill("Administration"); await form.getByLabel("Default action").fill("Assign to the travel coordinator");
  await form.getByRole("button", { name: "Create category" }).click(); await expect(page.getByRole("switch", { name: "Travel Desk active" })).toBeVisible();
  await page.getByRole("link", { name: "Analyze Email" }).first().click(); await page.getByLabel("Sender").fill("neha.rao@example.com"); await page.getByLabel("Subject").fill("Trip next week"); await page.getByLabel("Message", { exact: true }).fill("Please book a flight and a hotel in Pune for the client visit."); await page.getByRole("button", { name: "Analyze email" }).click();
  await expect(results(page).getByText("Travel Desk", { exact: true })).toBeVisible(); await expect(results(page).getByText("Semantic match")).toBeVisible(); await expect(results(page).getByText(/Not a probability/)).toBeVisible();
});
test("a correction is saved beside the original prediction", async ({ page }) => {
  await page.goto("/inbox/94"); await page.getByRole("button", { name: "Correct", exact: true }).click(); const form = page.getByRole("dialog"); await form.getByLabel("Priority").selectOption("HIGH"); await form.getByLabel("Reason (optional)").fill("Settlement is overdue"); await form.getByRole("button", { name: "Save correction" }).click();
  await expect(page.getByText(/Set by a person. The model predicted medium/)).toBeVisible(); await page.reload(); await expect(page.getByText("“Settlement is overdue”")).toBeVisible();
});
test("task status changes persist in the table and on the board", async ({ page }) => {
  await page.goto("/workflows"); const row = page.locator("tbody tr").first(); await row.getByRole("combobox").filter({ visible: true }).selectOption("ASSIGNED"); await expect(row.getByText("Assigned", { exact: true })).toBeVisible(); await expect(page.getByText("Task moved to assigned")).toBeVisible(); await page.reload(); await expect(page.locator("tbody tr").first().getByText("Assigned", { exact: true })).toBeVisible();
  await page.goto("/workflows?view=board"); const assigned = page.getByRole("region", { name: "Assigned" }), progress = page.getByRole("region", { name: "In progress" }); await assigned.getByRole("listitem").waitFor();
  const from = (await assigned.getByRole("listitem").boundingBox())!, to = (await progress.boundingBox())!;
  // Small steps, as a hand moves: a single jump does not always start a browser drag.
  await page.mouse.move(from.x + 24, from.y + 16); await page.mouse.down(); await page.mouse.move(from.x + 60, from.y + 30, { steps: 5 }); await page.mouse.move(to.x + 60, to.y + 80, { steps: 10 }); await page.mouse.up();
  await expect(progress.getByRole("listitem")).toHaveCount(1); await page.reload(); await expect(progress.getByRole("listitem")).toHaveCount(1);
});
test.describe("rejected change", () => {
  test.use({ allow: [/409/] });
  test("a refused status change is rolled back", async ({ page }) => {
    await page.route("**/api/v1/workflows/*", (route) => (route.request().method() === "PATCH" ? route.fulfill({ status: 409, contentType: "application/json", headers: { "Access-Control-Allow-Origin": "http://localhost:3000", "Access-Control-Allow-Credentials": "true" }, body: JSON.stringify({ error: { code: "conflict", message: "Cannot move from CLASSIFIED to RESOLVED", details: null } }) }) : route.continue()));
    await page.goto("/workflows?state=CLASSIFIED"); const row = page.locator("tbody tr").first(); await row.getByRole("combobox").filter({ visible: true }).selectOption("RESOLVED"); await expect(page.getByText("Cannot move from CLASSIFIED to RESOLVED")).toBeVisible(); await expect(row.getByText("Classified", { exact: true })).toBeVisible();
  });
});
test("importing the same CSV twice creates nothing new", async ({ page }) => {
  const csv = { name: "two.csv", mimeType: "text/csv", buffer: Buffer.from("sender,subject,body,received_at\nisha@example.com,Badge,Please issue a new access badge for me,2026-12-14T10:00:00+05:30\nbad,Badge,Text,2026-12-14T10:00:00+05:30\n") };
  await page.goto("/inbox");
  for (const [imported, present] of [["1", "0"], ["0", "1"]] as const) {
    await page.getByRole("button", { name: "Import CSV" }).click(); const dialog = page.getByRole("dialog"); await dialog.getByLabel("CSV file").setInputFiles(csv); await dialog.getByRole("button", { name: "Import 2 emails" }).click();
    await expect(dialog.getByText(/Import finished/)).toBeVisible(); const value = (label: string) => dialog.locator("dl > div", { hasText: label }).locator("dd"); await expect(value("Imported")).toHaveText(imported); await expect(value("Already present")).toHaveText(present); await expect(value("Failed")).toHaveText("1"); await expect(dialog.getByText(/Row 3/)).toBeVisible(); await dialog.getByRole("button", { name: "Done" }).click();
  }
});
test("simulation changes scores, is visible everywhere, and resets", async ({ page, request }) => {
  const stored = async () => (await (await request.get(`${API}/emails/export.csv`)).text()), before = await stored();
  await page.goto("/simulator"); await page.getByRole("tab", { name: "Other" }).click(); await page.getByLabel("Start from", { exact: true }).fill("2026-11-25T10:00"); await page.getByRole("button", { name: "+24 hours" }).click();
  await expect(page.getByText("25 Nov 2026, 10:00 am compared with 26 Nov 2026, 10:00 am")).toBeVisible(); expect(await page.locator("tbody tr").count()).toBeGreaterThan(3); await expect(page.getByText(/Time unresolved .* to /).first()).toBeVisible();
  // Cases that begin after the simulated time do not exist yet.
  const board = await (await request.get(`${API}/dashboard`)).json(); expect(board.open_conversations).toBeLessThan(150); await expect(page.locator("dl > div", { hasText: "Open cases" }).first()).toContainText(String(board.open_conversations));
  await page.getByRole("link", { name: "Overview", exact: true }).click(); await expect(page.getByText("Simulated time is active.")).toBeVisible(); expect(await stored()).toBe(before);
  await page.getByRole("button", { name: "Return to real time" }).click(); await expect(page.getByText("Simulated time is active.")).toHaveCount(0); expect((await (await request.get(`${API}/simulation/status`)).json()).active).toBe(false);
});
