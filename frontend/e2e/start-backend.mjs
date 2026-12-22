// Starts the real backend on a throwaway database seeded with the 300 demo emails.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";

const backend = resolve(import.meta.dirname, "../../backend"), work = resolve(import.meta.dirname, "../.e2e");
const python = [join(backend, ".venv/bin/python"), join(backend, ".venv/Scripts/python.exe")].find(existsSync);
if (!python) throw new Error("Backend environment not found. Follow backend/README.md first.");
rmSync(work, { recursive: true, force: true });
mkdirSync(work, { recursive: true });
const env = { ...process.env, PRIORIX_PORT: "8099", PRIORIX_DATABASE_URL: `sqlite:///${join(work, "e2e.db")}`, PRIORIX_CORS_ORIGINS: "http://localhost:3000", PRIORIX_LOG_LEVEL: "WARNING" };
const seeded = spawnSync(python, ["-m", "scripts.seed_database"], { cwd: backend, env, stdio: ["ignore", "ignore", "inherit"] });
if (seeded.status !== 0) process.exit(seeded.status ?? 1);
const server = spawn(python, ["-m", "app"], { cwd: backend, env, stdio: "inherit" });
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => server.kill());
server.on("exit", (code) => process.exit(code ?? 0));
