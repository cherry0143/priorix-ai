import { isValid, toDate } from "date-fns";
import { MISSING } from "./formatters";

export interface DatePreferences { timeZone: string; hour12: boolean }
type Input = string | number | Date | null | undefined;

const parse = (value: Input): Date | null => {
  if (value === null || value === undefined || value === "") return null;
  const date = toDate(typeof value === "string" ? Date.parse(value) : value);
  return isValid(date) ? date : null;
};

export function formatDateTime(value: Input, prefs: DatePreferences): string {
  const date = parse(value);
  return date ? new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: prefs.hour12, timeZone: prefs.timeZone }).format(date) : MISSING;
}
export function formatDate(value: Input, prefs: DatePreferences): string {
  const date = parse(value);
  return date ? new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: prefs.timeZone }).format(date) : MISSING;
}

const MINUTE = 60_000, HOUR = 60 * MINUTE, DAY = 24 * HOUR;
export function duration(milliseconds: number): string {
  const ms = Math.abs(milliseconds);
  if (ms < HOUR) return `${Math.max(1, Math.round(ms / MINUTE))}m`;
  if (ms < DAY) return `${Math.floor(ms / HOUR)}h`;
  return `${Math.floor(ms / DAY)}d`;
}
export function relativeTime(value: Input, now: number): string {
  const date = parse(value);
  if (!date) return MISSING;
  const difference = now - date.getTime();
  if (Math.abs(difference) < MINUTE) return "just now";
  return difference > 0 ? `${duration(difference)} ago` : `in ${duration(difference)}`;
}

export interface DeadlineState { label: string; tone: "overdue" | "soon" | "later" }
/** Display only. Urgency itself is always calculated by the backend. */
export function deadlineState(value: Input, now: number): DeadlineState | null {
  const date = parse(value);
  if (!date) return null;
  const left = date.getTime() - now;
  if (left < 0) return { label: `${duration(left)} overdue`, tone: "overdue" };
  return { label: `${duration(left)} left`, tone: left <= DAY ? "soon" : "later" };
}

/** Calendar day (YYYY-MM-DD) of an instant in a timezone. */
export const dayKey = (value: string | number | Date, timeZone: string) => new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(value));

function offsetMinutes(instant: number, timeZone: string): number {
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", second: "numeric" })
    .formatToParts(instant).map((p) => [p.type, Number(p.value)]));
  const wall = Date.UTC(parts.year ?? 0, (parts.month ?? 1) - 1, parts.day, parts.hour, parts.minute, parts.second);
  return Math.round((wall - Math.floor(instant / 1000) * 1000) / MINUTE);
}
/** A `datetime-local` value (wall time in `timeZone`) as an ISO instant. */
export function wallTimeToIso(value: string, timeZone: string): string {
  const asUtc = Date.parse(`${value}:00Z`);
  if (Number.isNaN(asUtc)) throw new RangeError("Invalid date and time");
  const first = asUtc - offsetMinutes(asUtc, timeZone) * MINUTE;
  return new Date(asUtc - offsetMinutes(first, timeZone) * MINUTE).toISOString();
}
export function isoToWallTime(value: string | number, timeZone: string): string {
  const instant = new Date(value).getTime();
  return new Date(instant + offsetMinutes(instant, timeZone) * MINUTE).toISOString().slice(0, 16);
}
/** Start or end of a calendar day in a timezone, for the received_from / received_to filters. */
export const dayBoundary = (day: string, edge: "start" | "end", timeZone: string) => (edge === "start" ? wallTimeToIso(`${day}T00:00`, timeZone) : new Date(Date.parse(wallTimeToIso(`${day}T23:59`, timeZone)) + 59_999).toISOString());
