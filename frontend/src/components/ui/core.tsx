import { cva, type VariantProps } from "class-variance-authority";
import { ChevronDown, LoaderCircle } from "lucide-react";
import { Slot } from "radix-ui";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

const button = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 rounded-lg text-[13px] font-medium whitespace-nowrap transition-colors duration-150 disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        primary: "bg-primary text-on-primary hover:bg-primary-hover active:bg-primary-hover",
        outline: "border border-border-strong/70 bg-surface hover:bg-surface-2 active:bg-surface-2",
        ghost: "text-muted hover:bg-surface-2 hover:text-foreground",
        danger: "bg-critical-solid text-white hover:opacity-90",
        link: "h-auto! px-0! text-primary-ink underline-offset-4 hover:underline",
      },
      size: { md: "h-9 px-3.5", sm: "h-8 px-2.5", icon: "size-9", "icon-sm": "size-7 rounded-md [&_svg]:size-3.5" },
    },
    defaultVariants: { variant: "outline", size: "md" },
  },
);
export function Button({ className, variant, size, asChild, loading, disabled, children, ...props }: ComponentProps<"button"> & VariantProps<typeof button> & { asChild?: boolean; loading?: boolean }) {
  if (asChild) return <Slot.Root className={cn(button({ variant, size }), className)} {...props}>{children}</Slot.Root>;
  return (
    <button type="button" className={cn(button({ variant, size }), className)} disabled={disabled || loading} aria-busy={loading || undefined} {...props}>
      {loading && <LoaderCircle className="animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

const field = "w-full rounded-lg border border-border-strong/70 bg-surface text-sm transition-colors placeholder:text-muted/80 hover:border-border-strong focus:border-primary focus:outline-2 focus:outline-offset-0 focus:outline-primary/25 aria-invalid:border-critical disabled:opacity-60";
export const Input = ({ className, ...props }: ComponentProps<"input">) => <input className={cn(field, "h-10 px-3", className)} {...props} />;
export const Textarea = ({ className, ...props }: ComponentProps<"textarea">) => <textarea className={cn(field, "thin-scroll px-3 py-2 leading-relaxed", className)} {...props} />;
export function Select({ className, children, ...props }: ComponentProps<"select">) {
  return (
    <span className={cn("relative inline-block", className)}>
      <select className={cn(field, "h-full min-h-9 appearance-none truncate pr-8 pl-3 text-[13px]")} {...props}>{children}</select>
      <ChevronDown className="pointer-events-none absolute top-1/2 right-2.5 size-3.5 -translate-y-1/2 text-muted" aria-hidden />
    </span>
  );
}

export function Field({ id, label, error, hint, children, className }: { id: string; label: string; error?: string; hint?: string; children: ReactNode; className?: string }) {
  return (
    <div className={cn("space-y-1.5", className)}>
      <label htmlFor={id} className="block text-[13px] font-medium">{label}</label>
      {children}
      {error ? <p id={`${id}-error`} role="alert" className="text-xs text-critical-ink">{error}</p> : hint ? <p id={`${id}-hint`} className="text-xs text-muted">{hint}</p> : null}
    </div>
  );
}
export const describe = (id: string, error?: string, hint?: string) => ({ id, "aria-invalid": error ? true : undefined, "aria-describedby": error ? `${id}-error` : hint ? `${id}-hint` : undefined });

export const Card = ({ className, ...props }: ComponentProps<"section">) => <section className={cn("min-w-0 rounded-card border bg-surface shadow-card", className)} {...props} />;
export function CardHeader({ title, description, action, className }: { title: string; description?: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <header className={cn("flex flex-wrap items-start justify-between gap-3 px-5 pt-3.5 pb-2.5 sm:flex-nowrap", className)}>
      <div className="min-w-0 wrap-anywhere">
        <h2 className="text-sm font-semibold tracking-tight">{title}</h2>
        {description && <p className="mt-0.5 text-xs text-muted">{description}</p>}
      </div>
      {action}
    </header>
  );
}
export const Skeleton = ({ className }: { className?: string }) => <span aria-hidden className={cn("skeleton block rounded", className)} />;
export const Kbd = ({ children }: { children: ReactNode }) => <kbd className="rounded border border-border-strong/60 bg-surface-2 px-1.5 py-px font-mono text-[11px] text-muted">{children}</kbd>;

/** Thin bar for a real fraction (0 to 1). */
export function Meter({ value, label, className, tone = "bg-primary" }: { value: number; label: string; className?: string; tone?: string }) {
  const percent = Math.min(Math.max(value, 0), 1) * 100;
  return (
    <div role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(percent)} className={cn("h-1.5 overflow-hidden rounded-full bg-surface-2 dark:bg-border", className)}>
      <div className={cn("h-full rounded-full transition-[width] duration-400 ease-out", tone)} style={{ width: `${percent}%` }} />
    </div>
  );
}
