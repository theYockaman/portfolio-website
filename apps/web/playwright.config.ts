/**
 * End-to-end tests: Chromium drives the public site and the built admin against the real API.
 *
 * `npm run e2e` builds dist/, then this config copies configs/, content/ and dist/ into a
 * fresh root under var/e2e/, makes an admin there with `portfolio users create-admin`, loads
 * the starter content with `portfolio site seed`, and starts `portfolio-api` on :8182. Every
 * run starts from a fresh database and never touches the development one in var/data/.
 *
 * The `setup` project gets a second API of its own on :8184 (root var/e2e-setup/) with no admin at
 * all, and walks the first-run setup wizard there with the code that server wrote.
 *
 * Set E2E_BASE_URL, E2E_USERNAME and E2E_PASSWORD (an admin of that stack) to test a stack
 * that is already running instead, such as the Docker one. The tests change its profile and
 * send it a contact message. The setup project is skipped then (that stack is set up already).
 */

import { execFileSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";
import { defineConfig, devices } from "@playwright/test";

const REPO = resolve(import.meta.dirname, "../..");
const external = process.env.E2E_BASE_URL;
const port = Number(process.env.E2E_API_PORT ?? 8182);
const setupPort = Number(process.env.E2E_SETUP_PORT ?? 8184);

/** The settings the API under test runs with (the admin command uses the same ones). */
const apiEnv = (root: string, apiPort = port): Record<string, string> => ({
  PORTFOLIO_ROOT: root,
  PORTFOLIO_ENV: "dev",
  PORTFOLIO_USE_LOCAL_CONFIG: "false",
  PORTFOLIO_API_HOST: "127.0.0.1",
  PORTFOLIO_API_PORT: String(apiPort),
});

// The config is loaded again in every worker; the env set here is inherited, so this runs once.
if (!external && !process.env.E2E_ROOT) {
  process.env.E2E_ROOT = makeRoot(join(REPO, "var/e2e"));
  process.env.E2E_SETUP_ROOT = makeRoot(join(REPO, "var/e2e-setup")); // no admin: the setup project's server
  process.env.E2E_USERNAME = "e2e-admin";
  process.env.E2E_PASSWORD = "e2e admin password";
  execFileSync("uv", ["run", "--no-sync", "portfolio", "users", "create-admin", process.env.E2E_USERNAME, "--password-stdin"], {
    cwd: REPO,
    env: { ...process.env, ...apiEnv(process.env.E2E_ROOT) },
    input: `${process.env.E2E_PASSWORD}\n`,
    stdio: ["pipe", "ignore", "inherit"],
  });
  execFileSync("uv", ["run", "--no-sync", "portfolio", "site", "seed"], {
    cwd: REPO,
    env: { ...process.env, ...apiEnv(process.env.E2E_ROOT) },
    stdio: ["ignore", "ignore", "inherit"],
  });
}
if (external && !(process.env.E2E_USERNAME && process.env.E2E_PASSWORD)) {
  throw new Error("E2E_BASE_URL needs E2E_USERNAME and E2E_PASSWORD: an admin of the stack under test");
}

/** A throwaway repository root holding just what the API reads, plus the built UI. */
function makeRoot(root: string): string {
  const dist = join(REPO, "apps/web/dist");
  if (!existsSync(join(dist, "index.html"))) {
    throw new Error("apps/web/dist is missing: run `npm run e2e` (it builds first) or `npm run build`");
  }
  rmSync(root, { recursive: true, force: true });
  mkdirSync(root, { recursive: true });
  cpSync(join(REPO, "configs"), join(root, "configs"), {
    recursive: true,
    filter: (source) => !source.startsWith(join(REPO, "configs/local")), // private settings stay out
  });
  cpSync(join(REPO, "content"), join(root, "content"), { recursive: true });
  cpSync(dist, join(root, "apps/web/dist"), { recursive: true });
  return root;
}

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: external ?? `http://127.0.0.1:${port}`,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "chromium", testIgnore: "setup.spec.ts", use: { ...devices["Desktop Chrome"] } },
    ...(external
      ? []
      : [{ name: "setup", testMatch: "setup.spec.ts",
        use: { ...devices["Desktop Chrome"], baseURL: `http://127.0.0.1:${setupPort}` } }]),
  ],
  webServer: external
    ? undefined
    : [
        {
          command: "uv run --no-sync portfolio-api",
          url: `http://127.0.0.1:${port}/livez`,
          reuseExistingServer: false, // a busy port fails loudly instead of testing some other server
          timeout: 60_000,
          env: apiEnv(process.env.E2E_ROOT ?? ""),
        },
        {
          command: "uv run --no-sync portfolio-api",
          url: `http://127.0.0.1:${setupPort}/livez`,
          reuseExistingServer: false,
          timeout: 60_000,
          env: apiEnv(process.env.E2E_SETUP_ROOT ?? "", setupPort),
        },
      ],
});
