import { expect, test as base } from "@playwright/test";

export const API = "http://localhost:8099/api/v1";
/** Exists only in the throwaway database that start-backend.mjs creates. */
export const ACCOUNT = { email: "e2e@example.com", password: "e2e-only-password" };
/** Every test fails on console errors, uncaught exceptions or failed requests it did not expect. */
export const test = base.extend<{ allow: RegExp[]; watch: void }>({
  allow: [[], { option: true }],
  watch: [async ({ page, allow }, use) => {
    const problems: string[] = [], note = (text: string) => { if (!allow.some((a) => a.test(text))) problems.push(text); };
    page.on("console", (m) => { if (m.type() === "error") note(`console: ${m.text()}`); });
    page.on("pageerror", (e) => note(`exception: ${e.message}`));
    page.on("response", (r) => { if (r.status() >= 400) note(`${r.status()} ${r.url()}`); });
    await use();
    expect(problems).toEqual([]);
  }, { auto: true }],
});
export { expect };
