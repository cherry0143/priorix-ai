import { useEffect, useState } from "react";

export function useDebounced<T>(value: T, delay = 300): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => { const id = setTimeout(() => setSettled(value), delay); return () => clearTimeout(id); }, [value, delay]);
  return settled;
}
/** True when a keystroke belongs to a field or an open dialog, so page shortcuts must ignore it. */
export function isTyping(event: KeyboardEvent): boolean {
  const target = event.target as HTMLElement | null;
  return !!target?.closest("input, textarea, select, [contenteditable=true], [role=dialog], [role=alertdialog]") || event.ctrlKey || event.metaKey || event.altKey;
}
