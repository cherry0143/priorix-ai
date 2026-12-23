// Starts the real backend on a throwaway database seeded with the 300 demo emails.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";

const backend = resolve(import.meta.dirname, "../../backend"), work = resolve(import.meta.dirname, "../.e2e");
const python = [join(backend, ".venv/bin/python"), join(backend, ".venv/Scripts/python.exe")].find(existsSync);
if (!python) throw new Error("Backend environment not found. Follow backend/README.md first.");
rmSync(work, { recursive: true, force: true });
mkdirSync(work, { recursive: true });
const env = { ...process.env, PRIORIX_PORT: "8099", PRIORIX_DATABASE_URL: `sqlite:///${join(work, "e2e.db")}`, PRIORIX_CORS_ORIGINS: "http://localhost:3000", PRIORIX_LOG_LEVEL: "WARNING",
  // Never the developer's own settings from backend/.env.
  PRIORIX_GOOGLE_CLIENT_ID: "", PRIORIX_GOOGLE_CLIENT_SECRET: "", PRIORIX_ALLOW_SIGNUP: "false", PRIORIX_TOKEN_KEY_FILE: join(work, "token.key") };
const account = "from datetime import datetime, timezone\nfrom app.container import build_engine, build_session_factory, init_database\nfrom app.config import get_settings\nfrom app.services.accounts import create_user\n"
  + "engine = build_engine(get_settings().database_url)\ninit_database(engine)\nwith build_session_factory(engine)() as s:\n    create_user(s, 'e2e@example.com', 'e2e-only-password', datetime.now(timezone.utc), True)\n    s.commit()\n";
const created = spawnSync(python, ["-c", account], { cwd: backend, env, stdio: ["ignore", "ignore", "inherit"] });
if (created.status !== 0) process.exit(created.status ?? 1);
const seeded = spawnSync(python, ["-m", "scripts.seed_database", "--owner", "e2e@example.com"], { cwd: backend, env, stdio: ["ignore", "ignore", "inherit"] });
if (seeded.status !== 0) process.exit(seeded.status ?? 1);
const server = spawn(python, ["-m", "app"], { cwd: backend, env, stdio: "inherit" });
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => server.kill());
server.on("exit", (code) => process.exit(code ?? 0));
