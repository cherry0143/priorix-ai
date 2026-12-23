import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { categories, critical, dashboard, emails, failure, openApp, review, stubBackend, workflows } from "./harness";

const user = userEvent.setup();
const emptyPage = { items: [], total: 0, page: 1, page_size: 20, pages: 0 };

describe("dashboard", () => {
  it("shows backend counts", async () => {
    stubBackend(); openApp("/");
    const card = await screen.findByRole("link", { name: /Total emails/ });
    expect(card).toHaveTextContent(String(dashboard.total_emails));
    const count = dashboard.by_priority.find((p) => p.name === "CRITICAL")!.count;
    expect(screen.getByRole("link", { name: /Urgent and not solved/ })).toHaveTextContent(String(dashboard.critical_unresolved));
    const due = screen.getByRole("link", { name: /Deadlines coming up/ }); expect(due).toHaveTextContent(`${dashboard.deadlines.overdue} already late`); expect(due).toHaveAttribute("href", "/inbox?due=overdue");
    expect(screen.getByRole("link", { name: new RegExp(`^Critical: ${count} emails`) })).toBeInTheDocument();
  });
  it("tells newcomers where to start and keeps every section", async () => {
    localStorage.clear(); stubBackend(); openApp("/"); expect(await screen.findByRole("link", { name: "Open the top email" })).toHaveAttribute("href", `/inbox/${(dashboard.top_priority_emails[0] as { id: number }).id}`);
    for (const name of ["Do these first", "Emails per day", "How urgent are the emails?", "Emails for each department", "Also check"]) expect(screen.getByRole("heading", { name })).toBeInTheDocument();
    for (const name of [/Tasks to do/, /Conversations still open/, /Need a person to check/, /Corrected by people/, /Duplicate emails/, /View all/]) expect(screen.getByRole("link", { name })).toBeInTheDocument();
    const steps = screen.getByRole("region", { name: /three steps/ }); expect(within(steps).getAllByRole("listitem")).toHaveLength(3); await user.click(within(steps).getByRole("button", { name: "Hide the three steps" })); expect(steps).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "How it works" })); expect(screen.getByRole("region", { name: /three steps/ })).toBeInTheDocument();
  });
  it("shows a loading state", async () => { stubBackend(({ path }) => (path.endsWith("/dashboard") ? "pending" : undefined)); openApp("/"); expect(await screen.findByRole("status", { name: "Loading dashboard" })).toBeInTheDocument(); });
  it("offers an import when there are no emails", async () => {
    stubBackend(({ path }) => (path.endsWith("/dashboard") ? { body: { ...dashboard, total_emails: 0, by_priority: [], top_priority_emails: [] } } : undefined)); openApp("/");
    expect(await screen.findByText("No emails yet")).toBeInTheDocument(); expect(screen.getByRole("button", { name: "Import CSV" })).toBeInTheDocument();
  });
  it("explains that the backend is unavailable and recovers", async () => {
    let online = false; stubBackend(() => (online ? undefined : "offline")); openApp("/");
    expect(await screen.findByText("Backend unavailable")).toBeInTheDocument(); expect(await screen.findByText("Backend offline")).toBeInTheDocument();
    online = true; await user.click(screen.getByRole("button", { name: "Try again" })); expect(await screen.findByRole("link", { name: /Total emails/ })).toBeInTheDocument();
  });
});

describe("an outdated backend", () => {
  const without = (value: object, key: string) => Object.fromEntries(Object.entries(value).filter(([k]) => k !== key));
  it.each([["/", "/dashboard", without(dashboard, "deadlines")], ["/inbox", "/emails", { ...emails, items: emails.items.map((e) => without(e, "message_count")) }], ["/workflows", "/workflows", { ...workflows, items: workflows.items.map((w) => without(w, "due_at")) }]])("is explained on %s instead of crashing", async (route, endpoint, body) => {
    stubBackend(({ path }) => (path === `/api/v1${endpoint}` ? { body } : undefined)); openApp(route);
    expect(await screen.findByText("Restart the backend")).toBeInTheDocument(); expect(screen.queryByText("This page stopped working")).toBeNull();
  });
});

describe("inbox", () => {
  const lists = (calls: ReturnType<typeof stubBackend>) => calls.filter((c) => c.path === "/api/v1/emails").map((c) => c.query);
  it("sends filters, search, sorting and paging to the backend and the URL", async () => {
    const calls = stubBackend(), router = openApp("/inbox");
    await user.click(await screen.findByRole("button", { name: "High" }));
    await waitFor(() => expect(lists(calls).at(-1)?.get("priority")).toBe("HIGH"));
    await user.type(screen.getByRole("searchbox", { name: "Search emails" }), "refund");
    await waitFor(() => expect(lists(calls).at(-1)?.get("search")).toBe("refund"));
    expect(lists(calls).filter((q) => q.get("search")).length).toBe(1); // debounced: one request, not six
    await user.selectOptions(screen.getByRole("combobox", { name: "Sort emails" }), "priority:desc");
    await user.click(await screen.findByRole("button", { name: "Next" }));
    await waitFor(() => expect(lists(calls).at(-1)?.get("page")).toBe("2"));
    expect(router.state.location.search).toBe("?priority=HIGH&q=refund&sort=priority&order=desc&page=2");
    await user.click(screen.getByRole("button", { name: "Clear all" })); await waitFor(() => expect(lists(calls).at(-1)?.get("priority")).toBeNull());
  });
  it("opens the selected email from the keyboard and ignores keys typed into search", async () => {
    stubBackend(); const router = openApp("/inbox"); await screen.findAllByText(emails.items[1]!.subject);
    await user.type(screen.getByRole("searchbox", { name: "Search emails" }), "j"); expect(router.state.location.pathname).toBe("/inbox");
    (document.activeElement as HTMLElement).blur(); await user.keyboard("j{Enter}");
    await waitFor(() => expect(router.state.location.pathname).toBe(`/inbox/${emails.items[1]!.id}`));
  });
  it("distinguishes no matches from an empty inbox", async () => { stubBackend(({ path }) => (path === "/api/v1/emails" ? { body: emptyPage } : undefined)); openApp("/inbox?priority=LOW"); expect(await screen.findByText("No emails match these filters")).toBeInTheDocument(); });
  it("shows a server error with a retry", async () => { stubBackend(({ path }) => (path === "/api/v1/emails" ? failure(500, "database_error", "A database error occurred; the change was rolled back") : undefined)); openApp("/inbox"); expect(await screen.findByText(/A database error occurred/)).toBeInTheDocument(); });
});

describe("lists use one request", () => {
  it("shows preview, deadline and status without loading each email", async () => {
    const calls = stubBackend(); openApp("/inbox"); await screen.findAllByText(emails.items[0]!.subject);
    expect(calls.filter((c) => /\/emails\/\d+$/.test(c.path))).toHaveLength(0);
    await user.click(screen.getByRole("button", { name: "Overdue" })); await waitFor(() => expect(calls.filter((c) => c.path === "/api/v1/emails").at(-1)?.query.get("deadline_status")).toBe("overdue"));
  });
  it("sends workflow filters to the backend", async () => {
    const calls = stubBackend(), router = openApp("/workflows"), last = () => calls.filter((c) => c.path === "/api/v1/workflows").at(-1)!.query;
    expect((await screen.findAllByText(workflows.items[0]!.email_subject)).length).toBeGreaterThan(0);
    await user.selectOptions(screen.getByRole("combobox", { name: "Priority" }), "CRITICAL"); await user.selectOptions(screen.getByRole("combobox", { name: "Due" }), "overdue"); await user.type(screen.getByRole("searchbox", { name: "Search tasks" }), "refund");
    await waitFor(() => expect(Object.fromEntries(last())).toMatchObject({ priority: "CRITICAL", deadline_status: "overdue", search: "refund" }));
    await user.click(screen.getByRole("button", { name: "Clear all" })); await waitFor(() => expect(router.state.location.search).toBe("")); expect(calls.some((c) => /\/emails\/\d+$/.test(c.path))).toBe(false);
  });
});

describe("email review", () => {
  it("shows the backend's factors, rules and entities, and highlights factor evidence", async () => {
    stubBackend(); openApp("/inbox/220");
    expect(await screen.findByRole("img", { name: `Priority score ${Math.round(critical.current_priority.score)} of 100, Critical` })).toBeInTheDocument();
    const impact = critical.prediction.priority.factors.business_impact;
    expect(screen.getByRole("meter", { name: `Business impact: ${impact.points} of ${impact.max_points} points` })).toBeInTheDocument();
    expect(screen.getByText("Severe risk override")).toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "Decision summary" })).getByText(critical.workflows[0]!.recommended_action)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /^Score 86 of 100: Business impact 25, .*plus .* from rules$/ })).toBeInTheDocument(); expect(document.querySelector("[data-focus]")).toBeNull();
    await user.click(screen.getByRole("button", { name: /Business impact/ }));
    const focused = [...document.querySelectorAll("[data-focus]")].map((e) => e.textContent).join("");
    expect(focused).toContain(impact.evidence[0]!.phrase);
  });
  it("switches highlighting off", async () => { stubBackend(); openApp("/inbox/94"); const toggle = await screen.findByRole("switch", { name: "Highlight evidence" }); expect(document.querySelectorAll("mark").length).toBeGreaterThan(2); await user.click(toggle); expect(document.querySelectorAll("mark")).toHaveLength(0); });
  it("asks the backend for a what-if result", async () => {
    const p = critical.prediction.priority, calc = (score: number, level: string) => ({ score, level, raw_score: score, factors: p.factors, rules: [], as_of: "" });
    const calls = stubBackend(({ path }) => (path.endsWith("/counterfactual") ? { body: { email_id: 220, disabled_factors: ["business_impact"], skipped_rules: ["severe_operational_risk"], original: calc(p.score, "CRITICAL"), counterfactual: calc(20.5, "LOW"), score_change: -65.8, persisted: false } } : undefined));
    openApp("/inbox/220"); await user.click(await screen.findByRole("switch", { name: "Include Business impact" }));
    expect(await screen.findByText(/changes from Critical to Low/)).toBeInTheDocument(); expect(calls.find((c) => c.path.endsWith("/counterfactual"))?.body).toEqual({ disabled_factors: ["business_impact"] });
  });
  it("sends a correction and keeps the original prediction visible", async () => {
    let saved = false;
    const corrected = { ...review, feedback_count: 1, effective: { ...review.effective, priority: { value: "HIGH", source: "human_override", predicted_value: "MEDIUM", override_reason: "x", overridden_at: null } } };
    const calls = stubBackend(({ method, path }) => { if (path.startsWith("/api/v1/feedback")) { if (method === "POST") saved = true; return { status: method === "POST" ? 201 : 200, body: method === "POST" ? {} : [] }; } return path === "/api/v1/emails/94" && saved ? { body: corrected } : undefined; });
    openApp("/inbox/94"); await user.click(await screen.findByRole("button", { name: "Correct" }));
    const dialog = await screen.findByRole("dialog"); expect(within(dialog).getByRole("button", { name: "Save correction" })).toBeDisabled();
    await user.selectOptions(within(dialog).getByLabelText("Priority"), "HIGH"); await user.click(within(dialog).getByRole("button", { name: "Save correction" }));
    expect(await screen.findByText(/Set by a person. The model predicted medium/)).toBeInTheDocument(); expect(calls.find((c) => c.method === "POST")?.body).toMatchObject({ email_id: 94, corrected_priority: "HIGH", corrected_category: null });
  });
  it("renders email markup as text", async () => { stubBackend(({ path }) => (path === "/api/v1/emails/94" ? { body: { ...review, email: { ...review.email, body: "<img src=x onerror=alert(1)>" } } } : undefined)); openApp("/inbox/94"); expect(await screen.findByText(/<img src=x onerror/)).toBeInTheDocument(); expect(document.querySelector("article img")).toBeNull(); });
  it("handles an unknown email", async () => { stubBackend(({ path }) => (path === "/api/v1/emails/9" ? failure(404, "not_found", "Email 9 does not exist") : undefined)); openApp("/inbox/9"); expect(await screen.findByText("Email not found")).toBeInTheDocument(); });
  it("never shows a missing score as zero", async () => { stubBackend(({ path }) => (path === "/api/v1/emails/94" ? { body: { ...review, current_priority: { level: null, score: null } } } : undefined)); openApp("/inbox/94"); expect(await screen.findByRole("img", { name: "Priority score not available" })).toHaveTextContent("–"); });
});

describe("analyze", () => {
  it("validates, sends only email fields and shows field errors from the backend", async () => {
    const calls = stubBackend(({ path }) => (path.endsWith("/analyze") ? failure(422, "validation_error", "Request validation failed", [{ field: "body.recipients", message: "Value error, not a valid email address" }]) : undefined));
    openApp("/analyze"); await user.click(await screen.findByRole("button", { name: "Analyze email" }));
    expect(await screen.findByText("Enter the sender's email address")).toBeInTheDocument(); expect(calls.some((c) => c.path.endsWith("/analyze"))).toBe(false);
    await user.click(screen.getByRole("button", { name: "Hidden production outage" })); await user.click(screen.getByRole("button", { name: "Analyze email" }));
    expect(await screen.findByText("not a valid email address")).toBeInTheDocument();
    const sent = calls.filter((c) => c.path.endsWith("/analyze")); expect(sent).toHaveLength(1);
    expect(Object.keys(sent[0]!.body as object).sort()).toEqual(["body", "in_reply_to", "persist", "received_at", "recipients", "sender", "subject"]);
  });
  it("shows the backend's result and its measured time", async () => {
    stubBackend(({ path }) => (path.endsWith("/analyze") ? { status: 201, body: { ...critical, stored: true, already_existed: false, processing_ms: 42 } } : undefined));
    openApp("/analyze"); await user.click(await screen.findByRole("button", { name: "Unclear department" })); await user.click(screen.getByRole("button", { name: "Analyze email" }));
    expect(await screen.findByText("Analyzed by the backend in 42 ms.")).toBeInTheDocument(); expect(screen.getByRole("link", { name: /Open full review/ })).toHaveAttribute("href", "/inbox/220");
  });
});

describe("categories", () => {
  it("validates and creates a category", async () => {
    const calls = stubBackend(({ method, path }) => (method === "POST" && path.endsWith("/categories") ? { status: 201, body: { ...categories[0], id: 99, name: "Travel Desk" } } : undefined));
    openApp("/categories"); await user.click(await screen.findByRole("button", { name: "Create category" })); const dialog = await screen.findByRole("dialog"), field = (name: string) => within(dialog).getByLabelText(name);
    await user.type(field("Name"), "Travel Desk"); await user.type(field("Department"), "Administration"); await user.type(field("Default action"), "Assign"); await user.click(within(dialog).getByRole("button", { name: "Create category" }));
    expect(await within(dialog).findByText(/Add a description or an example phrase/)).toBeInTheDocument();
    await user.type(field("Example phrases"), "Book a flight"); await user.click(within(dialog).getByRole("button", { name: "Create category" })); await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(calls.find((c) => c.method === "POST")?.body).toMatchObject({ name: "Travel Desk", example_phrases: ["Book a flight"], sla_hours: 48, is_active: true });
  });
  it("asks before disabling", async () => { const calls = stubBackend(({ method }) => (method === "PATCH" ? { body: categories[0] } : undefined)); openApp("/categories"); await user.click(await screen.findByRole("switch", { name: `${categories[0]!.name} active` })); expect(calls.some((c) => c.method === "PATCH")).toBe(false); await user.click(await screen.findByRole("button", { name: "Disable category" })); await waitFor(() => expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({ is_active: false })); });
});

describe("CSV import", () => {
  const drop = async (name: string, text: string) => { await user.click(await screen.findByRole("button", { name: "Import CSV" })); fireEvent.change(await screen.findByLabelText("CSV file"), { target: { files: [new File([text], name, { type: "text/csv" })] } }); };
  it("blocks files without the required columns", async () => { const calls = stubBackend(); openApp("/inbox"); await drop("a.csv", "sender,subject\na,b\n"); expect(await screen.findByText("Missing required columns: body, received_at")).toBeInTheDocument(); expect(screen.getByRole("button", { name: "Import" })).toBeDisabled(); expect(calls.some((c) => c.method === "POST")).toBe(false); });
  it("previews, uploads once and shows the backend's counts", async () => {
    const job = { id: "j", status: "COMPLETED", total: 1, processed: 1, created: 0, skipped_existing: 1, failed: 0, errors: [], ignored_columns: ["priority"], started_at: "2026-12-14T00:00:00Z", finished_at: "2026-12-14T00:00:01Z" };
    const calls = stubBackend(({ path }) => (path.includes("/upload") ? { status: 202, body: job } : undefined)); openApp("/inbox"); await drop("a.csv", "sender,subject,body,received_at,priority\na@example.com,Hi,Text,2026-12-14,HIGH\n");
    expect(await screen.findByText("priority (ignored)")).toBeInTheDocument(); await user.dblClick(screen.getByRole("button", { name: "Import 1 email" }));
    expect(await screen.findByText("Already present")).toBeInTheDocument(); expect(calls.filter((c) => c.method === "POST")).toHaveLength(1);
  });
});

describe("analytics, simulation and settings", () => {
  it("says so when evaluation reports are missing", async () => { stubBackend(({ path }) => (path.includes("/analytics") ? failure(503, "service_unavailable", "Report 'classification_report' is not available; run `python -m training.evaluate`") : undefined)); openApp("/analytics"); expect(await screen.findByText("Evaluation reports are not available")).toBeInTheDocument(); expect(screen.queryByText("0.0%")).toBeNull(); });
  it("keeps checks that could not be run apart from passed ones", async () => { stubBackend(); openApp("/analytics"); expect((await screen.findAllByText("Passed")).length).toBeGreaterThan(10); expect(screen.getAllByText("Not evaluated")).toHaveLength(3); expect(screen.getByText("13,015")).toBeInTheDocument(); expect(screen.getAllByText("35.1%").length).toBeGreaterThan(0); });
  it("shows an active simulation everywhere and resets it", async () => {
    let active = true; const status = () => ({ active, current_time: "2026-11-26T04:30:00Z", real_time: "2026-12-22T09:00:00Z", simulation_started_from: active ? "2026-11-25T04:30:00Z" : null, advanced_hours: active ? 24 : 0 });
    stubBackend(({ method, path }) => { if (path.endsWith("/simulation/reset") && method === "POST") active = false; return path.includes("/simulation/") ? { body: status() } : undefined; });
    openApp("/settings"); expect(await screen.findByText("Simulated time is active.")).toBeInTheDocument(); await user.click(screen.getByRole("button", { name: "Return to real time" })); await waitFor(() => expect(screen.queryByText("Simulated time is active.")).toBeNull());
  });
  it("lists only backend change records after advancing", async () => {
    const result = { active: true, current_time: "2026-11-26T04:30:00Z", real_time: "2026-12-22T09:00:00Z", simulation_started_from: "2026-11-25T04:30:00Z", previous_time: "2026-11-25T04:30:00Z", advanced_hours: 24, open_cases_recalculated: 69, changed: 1, level_changes: 1,
      items: [{ email_id: 94, conversation_id: 66, subject: "Settlement", before: { score: 60, level: "HIGH" }, after: { score: 78, level: "CRITICAL" }, changed_factors: { unresolved_duration: { before: 6.4, after: 9.8 } }, rules_after: [] }] };
    const calls = stubBackend(({ path }) => (path.endsWith("/advance") ? { body: result } : undefined)); openApp("/simulator"); await user.click(await screen.findByRole("button", { name: "+24 hours" }));
    expect(await screen.findByText("1 case became critical in this step.")).toBeInTheDocument(); expect(screen.getByText("Time unresolved 6.4 to 9.8")).toBeInTheDocument(); const latest = Date.parse(emails.items[0]!.received_at); expect(calls.find((c) => c.path.endsWith("/advance"))?.body).toEqual({ hours: 24, start: "latest_email", start_at: new Date(latest - 21 * 86_400_000).toISOString() });
  });
  it("does not show today's counts beside a simulated starting time", async () => {
    stubBackend(); openApp("/simulator"); const stage = await screen.findByRole("region", { name: "Simulation" }); await within(stage).findByText("Starts at");
    await waitFor(() => expect(within(stage).getByText("Open cases").nextSibling).toHaveTextContent("–"));
  });
  it("keeps every step of the simulation and can go back to one", async () => {
    const step = (from: string, to: string, subject: string) => ({ active: true, current_time: to, real_time: "2026-12-22T09:00:00Z", simulation_started_from: "2026-11-25T04:30:00Z", previous_time: from, advanced_hours: 24, open_cases_recalculated: 9, changed: 1, level_changes: 0,
      items: [{ email_id: subject === "First" ? 1 : 2, conversation_id: 1, subject, before: { score: 30, level: "MEDIUM" }, after: { score: 33, level: "MEDIUM" }, changed_factors: { unresolved_duration: { before: 3, after: 6 } }, rules_after: [] }] });
    const steps = [step("2026-11-25T04:30:00Z", "2026-11-26T04:30:00Z", "First"), step("2026-11-26T04:30:00Z", "2026-11-27T04:30:00Z", "Second")];
    stubBackend(({ path }) => (path.endsWith("/advance") ? { body: steps.shift() } : undefined)); openApp("/simulator"); const day = await screen.findByRole("button", { name: "+24 hours" });
    await user.click(day); await screen.findByRole("link", { name: "First" }); await user.click(day); await screen.findByRole("link", { name: "Second" });
    await user.click(within(screen.getByRole("list", { name: "Steps taken" })).getAllByRole("button")[0]!); expect(await screen.findByRole("link", { name: "First" })).toBeInTheDocument(); expect(screen.queryByRole("link", { name: "Second" })).toBeNull();
  });
  it("switches theme and stores only preferences", async () => { stubBackend(); openApp("/settings"); await user.click(await screen.findByRole("tab", { name: "Dark" })); await waitFor(() => expect(document.documentElement).toHaveClass("dark")); expect(Object.keys(localStorage)).toEqual(["priorix-preferences"]); expect(localStorage.getItem("priorix-preferences")).not.toMatch(/@/); });
  it("reports a degraded component", async () => { stubBackend(({ path }) => (path === "/ready" ? { body: { status: "degraded", components: { database: { ready: true }, classification_model: { ready: false, error: "Artifact for 'classifier' is missing" }, priority_model: { ready: true }, nlp_model: { ready: true }, embedding_model: { ready: true } } } } : undefined)); openApp("/settings"); expect(await screen.findByText("Artifact for 'classifier' is missing")).toBeInTheDocument(); expect(screen.getByText("Backend degraded")).toBeInTheDocument(); });
});
