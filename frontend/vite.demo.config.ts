// `npm run build:demo`: the website with saved results. It needs no server, so any static host can serve dist-demo.
// DEMO_BASE is the path it is served from: "/priorix-ai/" on GitHub Pages (default), "/" on Vercel.
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { copyFileSync, cpSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

const at = (path: string) => fileURLToPath(new URL(path, import.meta.url)), base = process.env.DEMO_BASE ?? "/priorix-ai/", out = process.env.DEMO_OUT ?? at("./dist-demo");
export default defineConfig({
  base,
  plugins: [react(), tailwindcss(), {
    name: "saved-results",
    closeBundle() {
      cpSync(at("./demo-data"), `${out}/data`, { recursive: true });
      copyFileSync(`${out}/index.html`, `${out}/404.html`); // GitHub Pages serves this for addresses such as /inbox/94
      writeFileSync(`${out}/.nojekyll`, "");
    },
  }],
  resolve: { alias: { "@": at("./src") } },
  define: { "import.meta.env.VITE_DEMO": JSON.stringify("true") },
  build: { outDir: out, emptyOutDir: true },
});
