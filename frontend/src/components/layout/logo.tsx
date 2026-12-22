import { cn } from "@/lib/utils";

/** An envelope whose flap and body form a forward arrow. */
export const LogoMark = ({ className, animated }: { className?: string; animated?: boolean }) => (
  <svg viewBox="0 0 24 24" fill="none" aria-hidden className={cn("size-7", className)}>
    <rect width="24" height="24" rx="6" className="fill-[#4f46e5]" />
    <path d="M4.75 7.25h9.5L19.5 12l-5.25 4.75h-9.5z" stroke="#fff" strokeWidth="1.7" strokeLinejoin="round" />
    <path d="m4.75 7.25 5.5 4.75-5.5 4.75" stroke="#fff" strokeWidth="1.7" strokeLinejoin="round" className={animated ? "animate-pulse" : undefined} />
  </svg>
);
export const Logo = () => (
  <span className="flex items-center gap-2.5">
    <LogoMark />
    <span className="text-[15px] font-bold tracking-[0.06em]">PRIORIX<span className="ml-1.5 text-[11px] font-medium tracking-normal text-muted">AI</span></span>
  </span>
);
export const PageLoader = () => <div role="status" aria-label="Loading page" className="flex min-h-[50vh] items-center justify-center"><LogoMark className="size-9" animated /></div>;
