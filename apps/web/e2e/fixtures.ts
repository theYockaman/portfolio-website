/**
 * Shared test setup. Import `test` and `expect` from here, not from `@playwright/test`.
 *
 * `as: "admin"` (the default) signs the browser in as the run's admin before the test, through the API, so the
 * page gets the real session cookie. `test.use({ as: null })` starts signed out, like a visitor.
 */

import { type APIRequestContext, test as base, expect } from "@playwright/test";

/** The run's admin (playwright.config.ts makes it, or E2E_USERNAME and E2E_PASSWORD). */
export const ADMIN = { username: process.env.E2E_USERNAME ?? "", password: process.env.E2E_PASSWORD ?? "" };
export const BROWSER = { "X-Requested-With": "portfolio" };

/** Sign `request` (and the browser it belongs to) in. */
export async function signIn(request: APIRequestContext, who: { username: string; password: string }): Promise<void> {
  const response = await request.post("/api/auth/login", { headers: BROWSER, data: who });
  expect(response.status(), await response.text()).toBe(200);
}

export const test = base.extend<{ as: "admin" | null }>({
  as: ["admin", { option: true }],
  page: async ({ page, as }, use) => {
    if (as) await signIn(page.request, ADMIN);
    await use(page);
  },
});

/** A value no other test or worker will use, so tests can share one database. */
export function unique(label: string): string {
  return `${label} ${test.info().workerIndex}-${Date.now()}`;
}

export { expect };
