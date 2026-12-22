import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { Tooltip } from "@/components/ui/overlays";
import { useDatePreferences } from "@/hooks/use-preferences";
import { humanize } from "@/lib/formatters";
import { ENTITY_KIND, type EvidenceKind } from "@/lib/evidence";
import { cn } from "@/lib/utils";
import type { EmailReview, Entity } from "@/types/api";
import { displayValue, KIND_STYLE } from "./email-reader";

export function CopyButton({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button type="button" aria-label={copied ? "Copied" : `Copy ${label}`} onClick={() => void navigator.clipboard.writeText(value).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500); }, () => {})} className="rounded p-1 hover:bg-foreground/10">
      {copied ? <Check className="size-3" aria-hidden /> : <Copy className="size-3" aria-hidden />}
    </button>
  );
}
export function EntityChip({ entity, kind }: { entity: Entity; kind: EvidenceKind }) {
  const prefs = useDatePreferences(), value = displayValue(entity.entity_type, entity.normalized_value, prefs, entity.attributes.has_time !== false), date = kind === "date";
  const text = date && entity.normalized_value ? value : entity.original_value;
  return (
    <span className={cn("inline-flex max-w-full items-center gap-1 rounded-md py-0.5 pr-1 pl-2 text-xs font-medium", KIND_STYLE[kind].mark)}>
      <Tooltip content={<>{humanize(entity.entity_type)}, found by {humanize(entity.method).toLowerCase()}.<br />Written as “{entity.original_value}”{entity.normalized_value ? `, read as ${value}` : ", could not be converted"}.{entity.attributes.ambiguous && <><br />The wording is ambiguous.</>}</>}>
        <span className="truncate">{text}{date && <span className="font-normal"> {humanize(entity.attributes.role?.replace(/_DATE$/, ""))}</span>}</span>
      </Tooltip>
      <CopyButton value={date ? text : (entity.normalized_value ?? entity.original_value)} label={entity.original_value} />
    </span>
  );
}

export function EntityDetails({ review }: { review: EmailReview }) {
  const e = review.entities, deadlines = e.deadlines, dates = e.dates.filter((d) => d.entity_type !== "DEADLINE");
  const groups: [string, Entity[]][] = [["Deadlines", deadlines], ["Names", e.names], ["Organizations", e.organizations], ["Locations", e.locations], ["Dates", dates], ["Amounts", e.monetary_amounts], ["References", e.reference_numbers]];
  const found = groups.filter(([, items]) => items.length), missing = groups.filter(([, items]) => !items.length).map(([label]) => label.toLowerCase());
  return (
    <div className="text-[13px]">
      <dl className="grid items-start gap-x-8 gap-y-2 xl:grid-cols-2">
        {found.map(([label, items]) => (
          <div key={label} className="grid grid-cols-[6.5rem_1fr] gap-2"><dt className="pt-0.5 text-muted">{label}</dt>
            <dd className="flex min-w-0 flex-wrap items-center gap-1.5">{items.map((item, i) => <EntityChip key={i} entity={item} kind={ENTITY_KIND[item.entity_type] ?? "location"} />)}</dd></div>))}
        {!!review.requested_actions.length && <div className="grid grid-cols-[6.5rem_1fr] gap-2"><dt className="pt-0.5 text-muted">Requests</dt>
          <dd className="flex flex-wrap gap-1.5">{review.requested_actions.map((a) => <span key={a.action_type} title={`“${a.phrase}”`} className={cn("rounded-md px-2 py-0.5 text-xs font-medium whitespace-nowrap", KIND_STYLE.action.mark)}>{humanize(a.action_type)}</span>)}</dd></div>}
      </dl>
      {!!missing.length && <p className={cn("text-xs text-muted", (found.length > 0 || review.requested_actions.length > 0) && "mt-3")}>Not found in this email: {missing.join(", ")}{review.requested_actions.length ? "" : ", requested actions"}.</p>}
    </div>
  );
}
