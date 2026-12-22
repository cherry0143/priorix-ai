import { useEffect, useMemo, useSyncExternalStore } from "react";
import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { DatePreferences } from "@/lib/date-utils";

export type Theme = "light" | "dark" | "system";
export type Density = "comfortable" | "compact";
interface Preferences {
  theme: Theme; sidebarCollapsed: boolean; timeZone: string; hour12: boolean; density: Density;
  set: (values: Partial<Omit<Preferences, "set">>) => void;
}
/** The only data this app stores in the browser: display choices, never email content. */
export const usePreferences = create<Preferences>()(persist((set) => ({
  theme: "system", sidebarCollapsed: false, timeZone: "Asia/Kolkata", hour12: true, density: "comfortable", set: (values) => set(values),
}), { name: "priorix-preferences", version: 1 }));

export function useDatePreferences(): DatePreferences {
  const timeZone = usePreferences((s) => s.timeZone), hour12 = usePreferences((s) => s.hour12);
  return useMemo(() => ({ timeZone, hour12 }), [timeZone, hour12]);
}

const query = "(prefers-color-scheme: dark)";
const subscribe = (notify: () => void) => { const media = matchMedia(query); media.addEventListener("change", notify); return () => media.removeEventListener("change", notify); };
export function useIsDark(): boolean {
  const theme = usePreferences((s) => s.theme);
  const system = useSyncExternalStore(subscribe, () => matchMedia(query).matches);
  return theme === "dark" || (theme === "system" && system);
}
export function useApplyTheme() {
  const dark = useIsDark();
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); }, [dark]);
}
