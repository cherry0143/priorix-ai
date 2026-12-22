import { Monitor, Moon, Sun } from "lucide-react";
import { usePreferences, type Theme } from "@/hooks/use-preferences";
import { Button } from "../ui/core";
import { Tooltip } from "../ui/overlays";

const NEXT: Record<Theme, Theme> = { light: "dark", dark: "system", system: "light" };
const ICON = { light: Sun, dark: Moon, system: Monitor };
export function ThemeToggle() {
  const theme = usePreferences((s) => s.theme), set = usePreferences((s) => s.set), Icon = ICON[theme];
  const label = `Theme: ${theme}. Switch to ${NEXT[theme]}`;
  return <Tooltip content={label}><Button variant="ghost" size="icon" aria-label={label} onClick={() => set({ theme: NEXT[theme] })}><Icon /></Button></Tooltip>;
}
