// Visual review helper: node e2e/shots.mjs <output dir> [name filter]. Needs the app on port 3000 and the sign-in saved by `npm run e2e`.
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";

const [out = "shots", filter = ""] = process.argv.slice(2), BASE = "http://localhost:3000";
mkdirSync(out, { recursive: true });
const pages = [["dashboard", "/"], ["inbox", "/inbox"], ["inbox-split", "/inbox?view=split&sort=priority"], ["review", "/inbox/220?list=sort%3Dpriority"], ["review-thread", "/inbox/94"], ["conversations", "/conversations"], ["workflows", "/workflows"], ["board", "/workflows?view=board"],
  ["analyze", "/analyze"], ["analytics", "/analytics"], ["simulator", "/simulator"], ["categories", "/categories"], ["settings", "/settings"]];
const sizes = { desktop: [1440, 900], laptop: [1366, 768], small: [1280, 720], tablet: [768, 1024], mobile: [390, 844] };
const jobs = [...pages.map(([n, u]) => [`${n}`, u, "desktop", "light"]), ...pages.map(([n, u]) => [`${n}-dark`, u, "desktop", "dark"]), ...pages.map(([n, u]) => [`${n}-mobile`, u, "mobile", "light"]), ...pages.map(([n, u]) => [`${n}-tablet`, u, "tablet", "light"]), ...pages.map(([n, u]) => [`${n}-small`, u, "small", "light"]), ...pages.map(([n, u]) => [`${n}-laptop`, u, "laptop", "light"]), ...pages.map(([n, u]) => [`${n}-laptop-dark`, u, "laptop", "dark"])].filter(([n]) => new RegExp(filter).test(n));
const browser = await chromium.launch({ channel: "chrome" });
const run = async ([name, url, size, scheme]) => {
  const context = await browser.newContext({ storageState: ".e2e/signed-in.json", viewport: { width: sizes[size][0], height: sizes[size][1] }, colorScheme: scheme, reducedMotion: "reduce" }), page = await context.newPage(), problems = [];
  page.on("console", (m) => { if (["error", "warning"].includes(m.type()) && !m.text().includes("Reduced Motion")) problems.push(m.text().slice(0, 200)); });
  page.on("pageerror", (e) => problems.push(`pageerror ${e.message.slice(0, 200)}`));
  page.on("response", (r) => { if (r.status() >= 400) problems.push(`${r.status()} ${r.url()}`); });
  await page.goto(BASE + url, { waitUntil: "networkidle" });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  if (overflow > 0) problems.push(`horizontal overflow ${overflow}px`);
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: name.endsWith("-mobile") || /^(review|analytics|settings)/.test(name) && !/laptop/.test(name) });
  if (problems.length) console.log(name, [...new Set(problems)]);
  await context.close();
};
for (let i = 0; i < jobs.length; i += 8) await Promise.all(jobs.slice(i, i + 8).map(run));
await browser.close();
console.log(`${jobs.length} screenshots in ${out}`);
