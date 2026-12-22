import { X } from "lucide-react";
import { AlertDialog as RAlert, Dialog as RDialog, Popover as RPopover, Switch as RSwitch, Tabs as RTabs, Tooltip as RTooltip } from "radix-ui";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";
import { Button } from "./core";

export const TooltipProvider = RTooltip.Provider;
export function Tooltip({ content, children, side = "top" }: { content: ReactNode; children: ReactNode; side?: "top" | "right" | "bottom" | "left" }) {
  if (!content) return children;
  return (
    <RTooltip.Root>
      <RTooltip.Trigger asChild>{children}</RTooltip.Trigger>
      <RTooltip.Portal>
        <RTooltip.Content side={side} sideOffset={6} collisionPadding={8} className="anim-overlay z-70 max-w-72 rounded-md bg-foreground px-2.5 py-1.5 text-xs leading-snug text-background shadow-pop">{content}</RTooltip.Content>
      </RTooltip.Portal>
    </RTooltip.Root>
  );
}

const overlay = "anim-overlay fixed inset-0 z-50 bg-black/40 dark:bg-black/60";
interface DialogProps { open: boolean; onOpenChange: (open: boolean) => void; title: string; description?: ReactNode; children: ReactNode; footer?: ReactNode; variant?: "dialog" | "sheet"; className?: string }
export function Dialog({ open, onOpenChange, title, description, children, footer, variant = "dialog", className }: DialogProps) {
  return (
    <RDialog.Root open={open} onOpenChange={onOpenChange}>
      <RDialog.Portal>
        <RDialog.Overlay className={overlay} />
        <RDialog.Content aria-describedby={description ? undefined : ""} className={cn(
          "fixed z-50 flex flex-col border bg-surface shadow-pop outline-none",
          variant === "sheet" ? "anim-sheet inset-y-0 right-0 w-full max-w-md border-y-0 border-r-0" : "anim-dialog top-1/2 left-1/2 max-h-[calc(100dvh-2rem)] w-[calc(100vw-2rem)] max-w-lg -translate-1/2 rounded-xl",
          className)}>
          <div className="flex items-start justify-between gap-4 border-b px-5 py-4">
            <div>
              <RDialog.Title className="text-base font-semibold tracking-tight">{title}</RDialog.Title>
              {description && <RDialog.Description className="mt-1 text-[13px] text-muted">{description}</RDialog.Description>}
            </div>
            <RDialog.Close asChild><Button variant="ghost" size="icon-sm" aria-label="Close"><X /></Button></RDialog.Close>
          </div>
          <div className="thin-scroll min-h-0 flex-1 overflow-y-auto px-5 py-4">{children}</div>
          {footer && <div className="flex flex-wrap justify-end gap-2 border-t px-5 py-3">{footer}</div>}
        </RDialog.Content>
      </RDialog.Portal>
    </RDialog.Root>
  );
}

export function ConfirmationDialog({ open, onOpenChange, title, description, confirmLabel, onConfirm, danger }: {
  open: boolean; onOpenChange: (open: boolean) => void; title: string; description: string; confirmLabel: string; onConfirm: () => void; danger?: boolean;
}) {
  return (
    <RAlert.Root open={open} onOpenChange={onOpenChange}>
      <RAlert.Portal>
        <RAlert.Overlay className={overlay} />
        <RAlert.Content className="anim-dialog fixed top-1/2 left-1/2 z-50 w-[calc(100vw-2rem)] max-w-md -translate-1/2 rounded-xl border bg-surface p-5 shadow-pop outline-none">
          <RAlert.Title className="text-base font-semibold tracking-tight">{title}</RAlert.Title>
          <RAlert.Description className="mt-2 text-[13px] text-muted">{description}</RAlert.Description>
          <div className="mt-5 flex justify-end gap-2">
            <RAlert.Cancel asChild><Button>Cancel</Button></RAlert.Cancel>
            <RAlert.Action asChild><Button variant={danger ? "danger" : "primary"} onClick={onConfirm}>{confirmLabel}</Button></RAlert.Action>
          </div>
        </RAlert.Content>
      </RAlert.Portal>
    </RAlert.Root>
  );
}

export function Popover({ trigger, children, align = "end", className }: { trigger: ReactNode; children: ReactNode; align?: "start" | "end"; className?: string }) {
  return (
    <RPopover.Root>
      <RPopover.Trigger asChild>{trigger}</RPopover.Trigger>
      <RPopover.Portal><RPopover.Content align={align} sideOffset={6} collisionPadding={12} className={cn("anim-dialog z-40 rounded-xl border bg-surface p-4 shadow-pop outline-none", className)}>{children}</RPopover.Content></RPopover.Portal>
    </RPopover.Root>
  );
}

export const Switch = ({ className, ...props }: ComponentProps<typeof RSwitch.Root>) => (
  <RSwitch.Root className={cn("inline-flex h-5 w-9 shrink-0 items-center rounded-full bg-border-strong p-0.5 transition-colors data-[state=checked]:bg-primary disabled:opacity-50", className)} {...props}>
    <RSwitch.Thumb className="size-4 rounded-full bg-white shadow transition-transform data-[state=checked]:translate-x-4" />
  </RSwitch.Root>
);

/** Segmented control for a small set of views. */
export function Segmented<T extends string>({ value, onChange, options, label, className }: { value: T; onChange: (value: T) => void; options: { value: T; label: ReactNode; name?: string }[]; label: string; className?: string }) {
  return (
    <RTabs.Root value={value} onValueChange={(v) => onChange(v as T)} className={className}>
      <RTabs.List aria-label={label} className="inline-flex rounded-lg border bg-surface-2 p-0.5">
        {options.map((o) => (
          <RTabs.Trigger key={o.value} value={o.value} aria-label={o.name} aria-controls={undefined}
            className="flex h-7.5 items-center gap-1.5 rounded-md px-2.5 text-[13px] font-medium whitespace-nowrap text-muted transition-colors hover:text-foreground data-[state=active]:bg-surface data-[state=active]:text-foreground data-[state=active]:shadow-sm dark:data-[state=active]:bg-border [&_svg]:size-4">{o.label}</RTabs.Trigger>
        ))}
      </RTabs.List>
    </RTabs.Root>
  );
}
