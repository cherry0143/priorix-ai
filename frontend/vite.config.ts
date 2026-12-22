import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  // The backend's default CORS list allows exactly these two local ports.
  server: { port: 5173, strictPort: true },
  preview: { port: 5173, strictPort: true },
  test: { environment: "jsdom", globals: true, testTimeout: 15_000, setupFiles: "./src/tests/setup.ts", include: ["src/tests/**/*.test.{ts,tsx}"], css: false },
});
