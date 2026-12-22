import { useQuery } from "@tanstack/react-query";
import { Command } from "cmdk";
import { LoaderCircle, Mail, Search } from "lucide-react";
import { Dialog as RDialog } from "radix-ui";
import { useState } from "react";
import { useNavigate } from "react-router";
import { useDebounced } from "@/hooks/use-debounced";
import { keys } from "@/lib/query-keys";
import { listEmails } from "@/services/emails";
import { PriorityBadge } from "../common/badges";
import { errorMessage } from "../common/states";
import { NAVIGATION } from "./sidebar";

const row = "flex h-10 cursor-pointer items-center gap-3 rounded-lg px-3 text-[13px] data-[selected=true]:bg-surface-2 [&>svg]:size-4 [&>svg]:text-muted";
const group = "[&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-xs [&_[cmdk-group-heading]]:font-medium [&_[cmdk-group-heading]]:text-muted";
export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const [text, setText] = useState("");
  const term = useDebounced(text.trim(), 200), navigate = useNavigate();
  const emails = useQuery({ queryKey: keys.emails.search(term), queryFn: ({ signal }) => listEmails({ search: term, sort: "priority", order: "desc", page: 1, page_size: 6 }, signal), enabled: open && term.length > 1 });
  const pages = NAVIGATION.flatMap((g) => g.items).filter((p) => p.label.toLowerCase().includes(text.trim().toLowerCase()));
  const change = (next: boolean) => { onOpenChange(next); if (!next) setText(""); };
  const go = (path: string) => { change(false); void navigate(path); };
  return (
    <RDialog.Root open={open} onOpenChange={change}>
      <RDialog.Portal>
        <RDialog.Overlay className="anim-overlay fixed inset-0 z-50 bg-black/40" />
        <RDialog.Content aria-describedby={undefined} className="anim-dialog fixed top-[14vh] left-1/2 z-50 w-[calc(100vw-2rem)] max-w-xl -translate-x-1/2 overflow-hidden rounded-xl border bg-surface shadow-pop outline-none">
          <RDialog.Title className="sr-only">Search emails and pages</RDialog.Title>
          <Command shouldFilter={false} label="Search">
            <div className="flex items-center gap-3 border-b px-4">
              {emails.isFetching ? <LoaderCircle className="size-4 animate-spin text-muted" aria-hidden /> : <Search className="size-4 text-muted" aria-hidden />}
              <Command.Input value={text} onValueChange={setText} placeholder="Search emails by subject, body or sender, or go to a page" className="h-12 flex-1 bg-transparent text-sm outline-none placeholder:text-muted" />
            </div>
            <Command.List className="thin-scroll max-h-[50vh] overflow-y-auto p-2">
              {emails.isError && <p className="px-3 py-2 text-[13px] text-critical-ink">{errorMessage(emails.error)}</p>}
              <Command.Empty className="px-3 py-6 text-center text-[13px] text-muted">{emails.isFetching || term !== text.trim() ? "Searching" : `Nothing matches “${text}”`}</Command.Empty>
              {!!emails.data?.items.length && <Command.Group heading={`Emails (${emails.data.total})`} className={group}>
                {emails.data.items.map((e) => (
                  <Command.Item key={e.id} value={`email-${e.id}`} onSelect={() => go(`/inbox/${e.id}`)} className={row}>
                    <Mail aria-hidden /><span className="min-w-0 flex-1 truncate">{e.subject || "(no subject)"}<span className="ml-2 text-muted">{e.sender}</span></span><PriorityBadge level={e.priority_level} />
                  </Command.Item>))}
                <Command.Item value="all-results" onSelect={() => go(`/inbox?q=${encodeURIComponent(term)}`)} className={row}><Search aria-hidden />Show all results in Smart Inbox</Command.Item>
              </Command.Group>}
              {!!pages.length && <Command.Group heading="Go to" className={group}>
                {pages.map(({ to, label, icon: Icon }) => <Command.Item key={to} value={to} onSelect={() => go(to)} className={row}><Icon aria-hidden />{label}</Command.Item>)}
              </Command.Group>}
            </Command.List>
          </Command>
        </RDialog.Content>
      </RDialog.Portal>
    </RDialog.Root>
  );
}
