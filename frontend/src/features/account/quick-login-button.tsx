import { ArrowDown, Zap } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useState } from "react";

/**
 * The one thing a new visitor should press, so it may move: it flexes, glows and catches the light in turn.
 * It rests while the person points at it or uses it, and always with reduced motion.
 */
export function QuickLoginButton({ onClick, disabled, pending = false }: { onClick: () => void; disabled: boolean; pending?: boolean }) {
  const still = useReducedMotion() ?? false, [held, setHeld] = useState(false), moving = !still && !held && !disabled;
  return (
    <div className="relative mt-10">
      <motion.span aria-hidden className="absolute -top-6 left-1/2 z-10 flex -translate-x-1/2 items-center gap-1 rounded-full bg-[#17152e] px-3 py-1 text-xs font-semibold whitespace-nowrap text-[#ffd75e] shadow-pop dark:bg-[#ffd75e] dark:text-[#17152e]"
        animate={moving ? { y: [0, -6, 0] } : { y: 0 }} transition={moving ? { duration: 0.9, repeat: Infinity, ease: "easeInOut" } : { duration: 0.2 }}>Start here<ArrowDown className="size-3" /></motion.span>
      {moving && [0, 0.8].map((delay) => <motion.span key={delay} aria-hidden className="absolute inset-0 rounded-xl border-2 border-[#f5c02c]" initial={{ opacity: 0 }} animate={{ opacity: [0.8, 0], scaleX: [1, 1.09], scaleY: [1, 1.45] }} transition={{ duration: 1.6, delay, repeat: Infinity, ease: "easeOut" }} />)}
      <motion.button type="button" disabled={disabled} aria-busy={pending || undefined} onClick={onClick} onPointerEnter={() => setHeld(true)} onPointerLeave={() => setHeld(false)} onFocus={() => setHeld(true)} onBlur={() => setHeld(false)} whileTap={{ scale: 0.97 }}
        animate={moving ? { scaleX: [1, 1.035, 0.99, 1.015, 1], scaleY: [1, 0.96, 1.05, 0.99, 1] } : { scaleX: 1, scaleY: 1 }} transition={moving ? { duration: 0.9, repeat: Infinity, repeatDelay: 0.9, ease: "easeInOut" } : { duration: 0.2 }}
        className="relative flex h-13 w-full items-center justify-center gap-2 overflow-hidden rounded-xl bg-[#f5c02c] text-base font-bold text-[#17152e] shadow-[0_8px_28px_-6px_rgb(245_192_44/0.75)] transition-colors hover:bg-[#ffcf45] disabled:opacity-60">
        {moving && <motion.span aria-hidden className="absolute inset-y-0 left-0 w-1/3 -skew-x-20 bg-linear-to-r from-transparent via-white/70 to-transparent" initial={{ x: "-150%" }} animate={{ x: "420%" }} transition={{ duration: 1.1, repeat: Infinity, repeatDelay: 1.3, ease: "easeInOut" }} />}
        <motion.span aria-hidden className="relative" animate={moving ? { rotate: [0, -16, 14, -8, 0] } : { rotate: 0 }} transition={moving ? { duration: 0.6, repeat: Infinity, repeatDelay: 1.2 } : { duration: 0.2 }}><Zap className="size-5" fill="currentColor" /></motion.span>
        <span className="relative">{pending ? "Opening…" : "Quick login"}</span>
      </motion.button>
    </div>
  );
}
