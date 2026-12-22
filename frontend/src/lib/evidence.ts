import type { Entity, EmailReview, FactorEvidence, FactorName, ModelTerm } from "@/types/api";

export type EvidenceKind = "person" | "organization" | "location" | "date" | "money" | "reference" | "action" | "urgency" | "focus";
export interface Mark { id: string; kind: EvidenceKind; start: number; end: number; title: string; value: string; normalized?: string | null; method?: string; detail?: string }
export interface Segment { text: string; marks: Mark[] }

export const ENTITY_KIND: Record<string, EvidenceKind> = {
  PERSON: "person", ORGANIZATION: "organization", LOCATION: "location", DATE: "date", DEADLINE: "date", MONETARY_AMOUNT: "money",
  INVOICE_NUMBER: "reference", TICKET_NUMBER: "reference", ORDER_ID: "reference", PURCHASE_ORDER: "reference", REFERENCE_ID: "reference",
};

/**
 * Split text at every mark boundary. Overlapping marks produce segments that carry all of them,
 * shortest first, so the most specific one decides the colour. Offsets count Unicode code points,
 * as Python does; indexing a JavaScript string directly would drift after an emoji.
 */
export function segmentText(text: string, marks: Mark[]): Segment[] {
  const characters = Array.from(text);
  const valid = marks.filter((m) => m.start >= 0 && m.end <= characters.length && m.start < m.end);
  const cuts = [...new Set([0, characters.length, ...valid.flatMap((m) => [m.start, m.end])])].sort((a, b) => a - b);
  const segments: Segment[] = [];
  for (let i = 0; i < cuts.length - 1; i++) {
    const start = cuts[i]!, end = cuts[i + 1]!;
    segments.push({
      text: characters.slice(start, end).join(""),
      marks: valid.filter((m) => m.start <= start && m.end >= end).sort((a, b) => a.end - a.start - (b.end - b.start)),
    });
  }
  return segments;
}

/** Code-point range of an exact quotation. Null when the backend's phrase is not in this text. */
export function findQuote(text: string, quote: string | null | undefined, within?: string | null): { start: number; end: number } | null {
  if (!quote) return null;
  const from = within ? Math.max(text.indexOf(within), 0) : 0;
  const index = text.indexOf(quote, from);
  if (index < 0) return null;
  const start = Array.from(text.slice(0, index)).length;
  return { start, end: start + Array.from(quote).length };
}

const entityMark = (entity: Entity, index: number): Mark | null => {
  const kind = ENTITY_KIND[entity.entity_type];
  if (!kind || entity.start === null || entity.end === null) return null;
  return { id: `entity-${index}`, kind, start: entity.start, end: entity.end, title: entity.entity_type, value: entity.original_value,
    normalized: entity.normalized_value, method: entity.method, detail: entity.attributes.role };
};

/** Entities and requested actions of one field, using the offsets supplied by the backend. */
export function entityMarks(review: EmailReview, field: "subject" | "body"): Mark[] {
  const { names, organizations, locations, dates, reference_numbers, monetary_amounts } = review.entities;
  const entities = [names, organizations, locations, dates, reference_numbers, monetary_amounts].flat().filter((e) => e.field === field);
  const marks = entities.map(entityMark).filter((m): m is Mark => m !== null);
  review.requested_actions.forEach((action, index) => {
    if (action.field === field) marks.push({ id: `action-${index}`, kind: "action", start: action.start, end: action.end, title: "Requested action", value: action.phrase, normalized: action.action_type, method: action.method });
  });
  return marks;
}

/** What a factor points to in this email. Evidence from other messages is not highlighted here. */
export function factorQuotes(evidence: FactorEvidence[], terms: ModelTerm[], factor: FactorName): { quote: string; within?: string }[] {
  if (factor === "ml_urgency") return terms.flatMap((t) => (t.original_phrase ? [{ quote: t.original_phrase }] : []));
  return evidence.filter((e) => e.type === "rule").flatMap((e) => (e.phrase ? [{ quote: e.phrase, within: e.evidence }] : e.evidence ? [{ quote: e.evidence }] : []));
}
export function quoteMarks(text: string, quotes: { quote: string; within?: string }[], kind: "focus" | "urgency", title: string): Mark[] {
  return quotes.flatMap(({ quote, within }, index) => {
    const range = findQuote(text, quote, within);
    return range ? [{ id: `${kind}-${index}`, kind, ...range, title, value: quote }] : [];
  });
}
