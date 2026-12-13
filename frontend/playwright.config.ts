import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, devices } from "@playwright/test";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");
const backendDir = path.resolve(rootDir, "backend");
const pythonExe = path.resolve(backendDir, ".venv", "Scripts", "python.exe");

const e2eDatabaseUrl =
  process.env.E2E_DATABASE_URL ??
  "postgresql+psycopg://postgres:postgres@localhost:5432/mental_wellness_sop_e2e";
const backendPort = 18000;
const frontendPort = 15173;
const backendUrl = `http://127.0.0.1:${backendPort}`;
const frontendUrl = `http://127.0.0.1:${frontendPort}`;

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60_000,
  expect: {
    timeout: 10_000,
  },
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: frontendUrl,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: `"${pythonExe}" -m uvicorn app.main:app --host 127.0.0.1 --port ${backendPort}`,
      cwd: backendDir,
      url: `${backendUrl}/health`,
      reuseExistingServer: false,
      timeout: 60_000,
      stdout: "pipe",
      stderr: "pipe",
      env: {
        ...process.env,
        DATABASE_URL: e2eDatabaseUrl,
        LLM_PROVIDER: "mock",
        FAISS_INDEX_PATH: "./data/e2e_faiss_index",
        LOCAL_STORAGE_PATH: "./data/e2e_storage",
        RAG_AUTO_SYNC_ON_PUBLISH: "true",
        CORS_ORIGINS: JSON.stringify([frontendUrl, `http://localhost:${frontendPort}`]),
      },
    },
    {
      command: `npx vite --host 127.0.0.1 --port ${frontendPort} --strictPort`,
      cwd: __dirname,
      url: frontendUrl,
      reuseExistingServer: false,
      timeout: 60_000,
      stdout: "pipe",
      stderr: "pipe",
      env: {
        ...process.env,
        VITE_API_BASE_URL: backendUrl,
      },
    },
  ],
});
