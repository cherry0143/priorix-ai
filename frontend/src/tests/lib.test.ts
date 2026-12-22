import { dailyVolume, firstDeadline, overallState, prioritySlices, toInboxRow } from "@/lib/adapters";
import { fileProblem, parseCsv, previewCsv } from "@/lib/csv";
import { dayBoundary, deadlineState, duration, formatDateTime, isoToWallTime, relativeTime, wallTimeToIso } from "@/lib/date-utils";
import { classificationScore, TRANSITIONS, WORKFLOW_STATES } from "@/lib/domain";
import { entityMarks, findQuote, quoteMarks, segmentText, type Mark } from "@/lib/evidence";
import { formatHours, formatNumber, formatPercent, formatPoints, formatScore, humanize, initials, MISSING } from "@/lib/formatters";
import { analyzeSchema, categorySchema } from "@/lib/validation";
import { ApiError, toApiError } from "@/services/api-client";
import type { Dashboard, EmailListItem, EmailReview } from "@/types/api";
import { reviewLink, toListQuery, withParams } from "@/features/inbox/inbox-params";
import dashboard from "./fixtures/dashboard.json";
import emails from "./fixtures/emails.json";
import fixture from "./fixtures/review.json";

const review = fixture as unknown as EmailReview;
const IST = { timeZone: "Asia/Kolkata", hour12: false };
const mark = (start: number, end: number, id: string): Mark => ({ id, kind: "person", start, end, title: "PERSON", value: "" });

describe("formatting", () => {
  it.each([null, undefined, Number.NaN])("shows a dash instead of zero for %s", (value) => {
    for (const format of [formatNumber, formatPercent, formatScore, formatPoints, formatHours]) expect(format(value)).toBe(MISSING);
  });
  it("keeps a real zero", () => { expect(formatScore(0)).toBe("0"); expect(formatPercent(0)).toBe("0.0%"); expect(formatHours(0)).toBe("0 min"); });
  it("formats scores, fractions and durations", () => {
    expect(formatScore(86.33)).toBe("86"); expect(formatPercent(0.3506)).toBe("35.1%"); expect(formatPoints(13.33)).toBe("13.3");
    expect([0.5, 7.25, 24, 48, 71.6, 72, 171]).toHaveLength(7);
    expect([0.5, 7.25, 24, 48, 71.6, 72, 171].map(formatHours)).toEqual(["30 min", "7.3 h", "24 h", "2 d", "3 d", "3 d", "7 d 3 h"]);
  });
  it("turns identifiers into labels", () => { expect(humanize("IN_PROGRESS")).toBe("In progress"); expect(humanize("ml_urgency")).toBe("ML urgency"); expect(humanize(null)).toBe(MISSING); expect(initials("asha.rao@example.com")).toBe("AR"); });
});

describe("dates", () => {
  const now = Date.parse("2026-12-14T06:00:00Z");
  it("shows instants in the chosen timezone", () => expect(formatDateTime("2026-12-14T04:30:00Z", IST)).toContain("10:00"));
  it("does not invent a date", () => { expect(formatDateTime(null, IST)).toBe(MISSING); expect(relativeTime("nonsense", now)).toBe(MISSING); expect(deadlineState(null, now)).toBeNull(); });
  it("describes deadlines", () => {
    expect(deadlineState("2026-12-14T04:00:00Z", now)).toEqual({ label: "2h overdue", tone: "overdue" });
    expect(deadlineState("2026-12-14T08:00:00Z", now)?.tone).toBe("soon"); expect(deadlineState("2026-12-20T08:00:00Z", now)).toEqual({ label: "6d left", tone: "later" });
    expect(duration(30_000)).toBe("1m"); expect(relativeTime("2026-12-13T06:00:00Z", now)).toBe("1d ago");
  });
  it("converts wall time both ways, across daylight saving", () => {
    expect(wallTimeToIso("2026-12-14T10:00", "Asia/Kolkata")).toBe("2026-12-14T04:30:00.000Z"); expect(isoToWallTime("2026-12-14T04:30:00Z", "Asia/Kolkata")).toBe("2026-12-14T10:00");
    expect(wallTimeToIso("2026-07-01T09:00", "America/New_York")).toBe("2026-07-01T13:00:00.000Z"); expect(wallTimeToIso("2026-01-01T09:00", "America/New_York")).toBe("2026-01-01T14:00:00.000Z");
    expect(dayBoundary("2026-12-14", "start", "Asia/Kolkata")).toBe("2026-12-13T18:30:00.000Z"); expect(dayBoundary("2026-12-14", "end", "Asia/Kolkata")).toBe("2026-12-14T18:29:59.999Z");
  });
});

describe("evidence highlighting", () => {
  it("splits text without losing characters", () => {
    const segments = segmentText("Hello Asha Rao", [mark(6, 14, "a")]);
    expect(segments.map((s) => s.text)).toEqual(["Hello ", "Asha Rao"]); expect(segments[1]!.marks[0]!.id).toBe("a");
  });
  it("handles overlaps, with the most specific mark first", () => {
    const segments = segmentText("abcdefgh", [mark(0, 6, "long"), mark(4, 8, "short")]);
    expect(segments.map((s) => [s.text, s.marks.map((m) => m.id)])).toEqual([["abcd", ["long"]], ["ef", ["short", "long"]], ["gh", ["short"]]]);
  });
  it("counts code points like the backend, so emoji do not shift marks", () => expect(segmentText("👍 pay ₹500", [mark(6, 10, "m")]).at(-1)!.text).toBe("₹500"));
  it("ignores offsets outside the text", () => expect(segmentText("abc", [mark(2, 99, "x"), mark(-1, 2, "y")])).toHaveLength(1));
  it("marks every backend entity at its exact text", () => {
    const text = Array.from(review.email.body), marks = entityMarks(review, "body");
    expect(marks.length).toBeGreaterThan(3);
    for (const m of marks) expect(text.slice(m.start, m.end).join("")).toBe(m.value);
  });
  it("highlights quotations only when they really occur", () => {
    expect(findQuote("Please refund me", "refund")).toEqual({ start: 7, end: 13 }); expect(findQuote("Please refund me", "missing")).toBeNull();
    expect(quoteMarks("abc", [{ quote: "zzz" }], "focus", "x")).toEqual([]);
  });
});

describe("adapters", () => {
  it("maps a list row without changing its values", () => {
    const item = emails.items[0] as EmailListItem, row = toInboxRow(item);
    expect(row).toMatchObject({ id: item.id, preview: item.preview, deadline: item.deadline, state: item.task_state, messages: item.message_count, followUps: item.customer_follow_ups });
    expect(toInboxRow({ ...item, task_state: null, deadline: null, subject: "" })).toMatchObject({ state: null, deadline: null, subject: "(no subject)" });
  });
  it("uses only the deadline the backend scored", () => {
    expect(firstDeadline(review)).toBeNull();
    const scored = structuredClone(review); scored.prediction.priority.factors.deadline.evidence = [{ type: "rule", deadline: "2026-12-15T11:30:00+00:00" }];
    expect(firstDeadline(scored)).toBe("2026-12-15T11:30:00+00:00");
  });
  it("counts priorities without inventing levels", () => {
    const slices = prioritySlices(dashboard as Dashboard);
    expect(slices.map((s) => s.level)).toEqual(["CRITICAL", "HIGH", "MEDIUM", "LOW"]); expect(slices.reduce((n, s) => n + s.count, 0)).toBe(dashboard.total_emails); expect(slices.reduce((n, s) => n + s.share, 0)).toBeCloseTo(1);
    expect(prioritySlices({ ...dashboard, by_priority: [] } as Dashboard).every((s) => s.count === 0 && s.share === 0)).toBe(true);
  });
  it("groups activity by local day and fills gaps", () => {
    expect(dailyVolume(["2026-12-14T20:00:00Z", "2026-12-17T01:00:00Z"], "Asia/Kolkata")).toEqual([{ day: "2026-12-15", count: 1 }, { day: "2026-12-16", count: 0 }, { day: "2026-12-17", count: 1 }]); expect(dailyVolume([], "UTC")).toEqual([]);
  });
  it("reports the least finished task state", () => { expect(overallState(["RESOLVED", "ASSIGNED"])).toBe("ASSIGNED"); expect(overallState([])).toBeNull(); });
});

describe("classification score", () => {
  it("never calls a similarity a probability", () => {
    const semantic = structuredClone(review.prediction); semantic.category_engine = "semantic_category"; Object.assign(semantic.category_details, { probability: null, semantic_similarity: 0.56 });
    expect(classificationScore(semantic)).toMatchObject({ label: "Similarity", value: "0.56" }); expect(classificationScore(semantic)!.note).toContain("Not a probability");
    expect(classificationScore(review.prediction)?.label).toBe("Probability");
    expect(classificationScore({ ...semantic, category_engine: "keyword_baseline" })).toBeNull();
  });
  it("has transitions for every workflow state", () => expect(Object.keys(TRANSITIONS).sort()).toEqual([...WORKFLOW_STATES].sort()));
});

describe("inbox parameters", () => {
  it("reads valid values and drops invalid ones", () => {
    const q = toListQuery(new URLSearchParams("priority=SEVERE&sort=password&page=-4&from=yesterday&review=1&q= refund "), "Asia/Kolkata");
    expect(q).toMatchObject({ priority: undefined, sort: "received_at", order: "desc", page: 1, received_from: undefined, needs_review: true, search: "refund" });
  });
  it("reads the case and deadline filters", () => {
    const read = (text: string) => { const { unresolved, deadline_status } = toListQuery(new URLSearchParams(text), "UTC"); return [unresolved, deadline_status]; };
    expect(read("case=open&due=overdue")).toEqual([true, "overdue"]); expect(read("case=resolved")).toEqual([false, undefined]); expect(read("case=x&due=soon")).toEqual([undefined, undefined]);
  });
  it("returns to page 1 when a filter changes", () => { expect(withParams(new URLSearchParams("page=3"), { priority: "HIGH" }).toString()).toBe("priority=HIGH"); expect(withParams(new URLSearchParams("q=a&page=3"), { page: "4" }).get("q")).toBe("a"); });
  it("remembers the list in review links", () => expect(new URL(reviewLink(5, new URLSearchParams("priority=HIGH&page=2")), "http://x").searchParams.get("list")).toBe("priority=HIGH&page=2"));
});

describe("CSV", () => {
  it("parses quotes, commas and line breaks", () => expect(parseCsv('\uFEFFa,b\r\n"x, ""y""","line 1\nline 2"\r\n')).toEqual([["a", "b"], ['x, "y"', "line 1\nline 2"]]));
  it("reports missing and ignored columns", () => { const p = previewCsv("sender,subject,priority\na,b,HIGH\n"); expect(p.missing).toEqual(["body", "received_at"]); expect(p.ignored).toEqual(["priority"]); expect(p.rowCount).toBe(1); });
  it("rejects unusable files", () => { expect(fileProblem({ name: "a.xlsx", size: 5 })).toMatch(/\.csv/); expect(fileProblem({ name: "a.csv", size: 0 })).toMatch(/empty/); expect(fileProblem({ name: "a.csv", size: 11 * 1024 * 1024 })).toMatch(/10 MB/); expect(fileProblem({ name: "A.CSV", size: 5 })).toBeNull(); });
});

describe("validation and errors", () => {
  const email = { sender: "Asha <asha@example.com>", recipients: "", subject: "", body: "Hi", receivedAt: "2026-12-14T10:00", inReplyTo: "", persist: true };
  it("checks analysis input", () => { expect(analyzeSchema.safeParse(email).success).toBe(true); expect(analyzeSchema.safeParse({ ...email, sender: "asha" }).success).toBe(false); expect(analyzeSchema.safeParse({ ...email, body: " " }).success).toBe(false); });
  it("requires text to match a category by meaning", () => { const c = { name: "Travel", description: "", examples: "", default_department: "Admin", default_action: "Book", sla_hours: 24 }; expect(categorySchema.safeParse(c).success).toBe(false); expect(categorySchema.safeParse({ ...c, examples: "Book a flight" }).success).toBe(true); });
  it("normalizes backend validation errors", () => {
    const error = toApiError(422, { error: { code: "validation_error", message: "Request validation failed", details: [{ field: "body.sender", message: "Value error, not a valid email address" }] } });
    expect(error.fields).toEqual({ sender: "not a valid email address" }); expect(error.transient).toBe(false);
  });
  it.each([400, 401, 403, 404, 409, 422, 429, 500, 503])("has a readable message for status %i without a body", (status) => { const e = toApiError(status, "<html>Traceback</html>"); expect(e.message).not.toMatch(/html|Traceback/); expect(e.message.length).toBeGreaterThan(10); });
  it("retries reads only for temporary failures", () => { expect(new ApiError("network", "x").transient).toBe(true); expect(toApiError(503, null).transient).toBe(true); expect(toApiError(500, null).transient).toBe(false); });
});
