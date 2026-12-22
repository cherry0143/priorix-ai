/** Missing values are always shown as a dash, never as zero. */
export const MISSING = "\u2013";

const present = (value: number | null | undefined): value is number => typeof value === "number" && Number.isFinite(value);

export const formatNumber = (value: number | null | undefined, digits = 0) =>
  present(value) ? value.toLocaleString("en-IN", { maximumFractionDigits: digits, minimumFractionDigits: digits }) : MISSING;

/** Takes a fraction: 0.351 -> "35.1%". */
export const formatPercent = (fraction: number | null | undefined, digits = 1) => (present(fraction) ? `${(fraction * 100).toFixed(digits)}%` : MISSING);

export const formatScore = (score: number | null | undefined) => (present(score) ? String(Math.round(score)) : MISSING);
export const formatPoints = (points: number | null | undefined) => (present(points) ? String(Number(points.toFixed(1))) : MISSING);

export function formatHours(hours: number | null | undefined): string {
  if (!present(hours)) return MISSING;
  if (hours < 1) return `${Math.round(hours * 60)} min`;
  if (hours < 48) return `${Number(hours.toFixed(hours < 10 ? 1 : 0))} h`;
  const total = Math.round(hours), rest = total % 24;
  return rest ? `${Math.floor(total / 24)} d ${rest} h` : `${total / 24} d`;
}

const SPECIAL: Record<string, string> = {
  ml_urgency: "ML urgency", follow_ups: "Follow-ups", unresolved_duration: "Time unresolved", escalation: "Escalation", business_impact: "Business impact",
  deadline: "Deadline proximity", spacy: "spaCy", regex: "Pattern match", dateparser: "Date parser", rule: "Date rule",
};
/** snake_case or UPPER_CASE identifiers from the API as sentence-case labels. */
export function humanize(value: string | null | undefined): string {
  if (!value) return MISSING;
  const special = SPECIAL[value];
  if (special) return special;
  const text = value.replace(/_/g, " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function initials(address: string): string {
  const parts = (address.split("@")[0] ?? "").split(/[._-]+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "?") + (parts.length > 1 ? (parts.at(-1)?.[0] ?? "") : "")).toUpperCase();
}

export const plural = (count: number, one: string, many = `${one}s`) => `${formatNumber(count)} ${count === 1 ? one : many}`;
