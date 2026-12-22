import { QueryClientProvider, type QueryClient } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import type { ReactNode } from "react";
import { Toaster } from "sonner";
import { TooltipProvider } from "@/components/ui/overlays";
import { useIsDark } from "@/hooks/use-preferences";

export function Providers({ client, children }: { client: QueryClient; children: ReactNode }) {
  return (
    <QueryClientProvider client={client}>
      <MotionConfig reducedMotion="user">
        <TooltipProvider delayDuration={250}>{children}</TooltipProvider>
        <Toaster theme={useIsDark() ? "dark" : "light"} position="bottom-right" closeButton toastOptions={{ style: { fontFamily: "var(--font-sans)" } }} />
      </MotionConfig>
    </QueryClientProvider>
  );
}
