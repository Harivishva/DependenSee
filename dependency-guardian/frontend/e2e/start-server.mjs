// Starts an isolated backend (fresh SQLite file, offline vulnerability mode) that also serves the built frontend.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, rmSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const backend = resolve(here, "..", "..", "backend");
const python = process.platform === "win32" ? join(backend, ".venv", "Scripts", "python.exe") : join(backend, ".venv", "bin", "python");
const dataDir = join(backend, "data");
mkdirSync(dataDir, { recursive: true });
const db = join(dataDir, "e2e.db");
for (const f of [db, `${db}-journal`]) if (existsSync(f)) rmSync(f);

const port = process.env.E2E_PORT ?? "8473";
const child = spawn(python, ["-m", "uvicorn", "app.main:app", "--port", port, "--log-level", "warning"], {
  cwd: backend,
  stdio: "inherit",
  env: { ...process.env, DEPENDENSEE_DATABASE_URL: `sqlite:///${db.replaceAll("\\", "/")}`, DEPENDENSEE_OFFLINE_MODE: "true", DEPENDENSEE_RATE_LIMIT_PER_MINUTE: "100000", DEPENDENSEE_UPLOAD_RATE_LIMIT_PER_MINUTE: "1000" },
});
const stop = () => { child.kill(); process.exit(0); };
process.on("SIGINT", stop);
process.on("SIGTERM", stop);
child.on("exit", (code) => process.exit(code ?? 0));
