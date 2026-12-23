/** True only in the website built by `npm run build:demo`: real saved results, no server. */
export const DEMO = import.meta.env.VITE_DEMO === "true";
/** The moment at which the results were saved. The demo stays there, so deadlines keep their meaning. Same value as in backend/scripts/export_saved_demo.py. */
export const DEMO_NOW = "2026-12-16T03:30:00Z";
export const DEMO_USER = "guest@priorix.local";
/** Current time, or the demo's fixed moment. */
export const presentTime = () => (DEMO ? Date.parse(DEMO_NOW) : Date.now());
