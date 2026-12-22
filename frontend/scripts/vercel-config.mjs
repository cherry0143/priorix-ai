// Writes vercel.json so the hosted app forwards API calls to the backend's current public address.
// Usage: npm run vercel:config -- https://your-words.trycloudflare.com
import { writeFileSync } from "node:fs";

let origin;
try { origin = new URL(process.argv[2] ?? ""); } catch { /* reported below */ }
if (origin?.protocol !== "https:" || /^(localhost|127\.|\[)/.test(origin.hostname)) {
  console.error("Give the public https address of the backend, for example:\n  npm run vercel:config -- https://your-words.trycloudflare.com");
  process.exit(1);
}
const to = (path) => `${origin.origin}${path}`;
writeFileSync(new URL("../vercel.json", import.meta.url), `${JSON.stringify({
  $schema: "https://openapi.vercel.sh/vercel.json",
  framework: "vite",
  buildCommand: "VITE_API_BASE_URL=same-origin npx vite build",
  outputDirectory: "dist",
  rewrites: [
    { source: "/api/:path*", destination: to("/api/:path*") },
    { source: "/ready", destination: to("/ready") },
    { source: "/((?!api/|ready$).*)", destination: "/index.html" },
  ],
}, null, 2)}\n`);
console.log(`vercel.json now points to ${origin.origin}\nNext: npx vercel --prod`);
