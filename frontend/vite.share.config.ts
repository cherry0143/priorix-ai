// `npm run share`: serves the built app and forwards API calls to the local backend, so a tunnel
// needs only one address. It listens on this computer only; the tunnel decides who can reach it.
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig, type ProxyOptions } from "vite";

const backend: ProxyOptions = {
  target: process.env.PRIORIX_BACKEND ?? "http://127.0.0.1:8000",
  changeOrigin: true,
  configure: (proxy) => proxy.on("proxyReq", (request) => {
    // The backend accepts local callers only, and would otherwise read the visitor's address here.
    for (const header of request.getHeaderNames()) if (/^(x-forwarded-|x-real-ip|forwarded$|cf-)/i.test(header)) request.removeHeader(header);
  }),
};
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  define: { "import.meta.env.VITE_API_BASE_URL": JSON.stringify("same-origin") },
  build: { outDir: "dist-share" },
  preview: { host: "127.0.0.1", port: 4173, strictPort: true, allowedHosts: [".trycloudflare.com"], proxy: { "/api": backend, "/ready": backend } },
});
