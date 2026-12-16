/**
 * The first-run setup wizard, end to end, on a server of its own with no admin (the `setup` project in
 * playwright.config.ts). One test walks every step; it reads the setup code from the file the server wrote, as an
 * operator would. Then setup is locked, in the browser and the API.
 *
 * A second test then runs `portfolio setup reset --keep-data` on that server, as an operator handing a running site
 * back to the wizard, and takes over the old admin account: the content stays.
 *
 * With E2E_SCREENSHOTS=<folder> it also saves a picture of each step (the README's screenshots).
 */

import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "@playwright/test";
import { BROWSER, expect, test } from "./fixtures";

test.use({ as: null });
test.describe.configure({ mode: "serial" }); // one server, set up once

const root = (): string => process.env.E2E_SETUP_ROOT ?? "";
const codeFile = (): string => join(root(), "var/data/setup-code.txt");
const ADMIN = { username: "setup-admin", password: "a long setup password" }; // a throwaway test value

async function snap(page: Page, name: string): Promise<void> {
  const folder = process.env.E2E_SCREENSHOTS;
  if (folder) await page.screenshot({ path: join(folder, `${name}.png`) });
}

test("a new install is set up in the browser, then setup is locked", async ({ page, browser }) => {
  test.skip(!root(), "needs the setup project's own server");
  const code = readFileSync(codeFile(), "utf-8").trim();
  expect(code).toMatch(/^[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$/);

  // The admin opens the wizard while there is no admin; /setup is the address the install prints. The public site
  // is still the public site.
  await page.goto("/admin/");
  await expect(page.getByRole("heading", { name: "Set up your portfolio" })).toBeVisible();
  await page.goto("/setup");
  await expect(page).toHaveURL(/\/admin\/#\/setup$/);
  await expect(page.getByRole("heading", { name: "Welcome to your portfolio" })).toBeVisible();
  for (const label of ["Welcome", "Admin account", "Your site", "GitHub"]) {
    await expect(page.getByText(label, { exact: true }).first()).toBeVisible();
  }
  expect(await page.content()).not.toContain(code);
  await snap(page, "1-welcome"); // before anything is typed: no code in the picture
  expect(await (await page.request.get("/api/setup")).text()).not.toContain(code);

  // Welcome: a wrong code is refused; the right one, typed in lower case, is not.
  await page.getByRole("textbox", { name: "Setup code" }).fill("WRNG-CODE-HERE");
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByRole("alert")).toContainText("That setup code is wrong");
  await page.getByRole("textbox", { name: "Setup code" }).fill(code.toLowerCase());
  await page.getByRole("button", { name: "Next" }).click();

  // The admin account, with live hints.
  await expect(page.getByRole("heading", { name: "Create your admin account" })).toBeVisible();
  await page.getByRole("textbox", { name: "Username" }).fill(ADMIN.username);
  const password = page.locator("input[name=password]");
  const confirm = page.locator("input[name=confirm]");
  await password.fill("short");
  await expect(page.getByText("3 more characters needed")).toBeVisible();
  await password.fill(ADMIN.password);
  await expect(page.getByText(/^Strength: (Fair|Good|Strong)$/)).toBeVisible();
  await confirm.fill("a long setup passwerd");
  await expect(page.getByText("Passwords don't match")).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("The two passwords don't match. Type the same password in both.")).toBeVisible();
  await confirm.fill(ADMIN.password);
  await expect(page.getByText("Passwords match")).toBeVisible();
  await expect(page.getByText("The two passwords don't match")).toHaveCount(0); // an old message goes once you type
  await snap(page, "2-admin");
  await page.getByRole("button", { name: "Next" }).click();

  // The site: a name and a time zone. No sign-up choice: a portfolio has one admin.
  await expect(page.getByRole("heading", { name: "Your site" })).toBeVisible();
  await expect(page.getByRole("radio")).toHaveCount(0);
  await page.getByRole("textbox", { name: "Site name" }).fill("E2E Portfolio");
  await page.getByLabel("Time zone").selectOption("Europe/London");
  await snap(page, "3-site");
  await page.getByRole("button", { name: "Next" }).click();

  // The site feature's own step (features/site/setup_steps.py), checked by the server; optional.
  await expect(page.getByRole("heading", { name: "GitHub" })).toBeVisible();
  await page.getByRole("textbox", { name: "GitHub username" }).fill("not a name!");
  await page.getByRole("button", { name: "Finish setup" }).click();
  await expect(page.getByText("letters, digits and single hyphens")).toBeVisible();
  await page.getByRole("textbox", { name: "GitHub username" }).fill("@octocat");
  await snap(page, "4-github");
  await page.getByRole("button", { name: "Finish setup" }).click();

  // Done, signed in: the admin opens. Finishing hashes the password, which is slow while other tests run.
  await expect(page.getByText(`Signed in as ${ADMIN.username}`)).toBeVisible({ timeout: 20_000 });
  await expect(page).toHaveURL(/\/admin\/#\/$/);
  const status = await (await page.request.get("/api/auth/status")).json();
  expect(status).toMatchObject({ users: true, setup: false, app_name: "E2E Portfolio", signup: "off" });
  const profile = await (await page.request.get("/api/site/profile")).json();
  expect(profile.github_username).toBe("octocat");

  // Locked: the code file is gone, the wizard sends you on, and the API refuses another claim.
  expect(existsSync(codeFile())).toBe(false);
  expect(await (await page.request.get("/api/setup")).json()).toEqual({ needed: false });
  const again = await page.request.post("/api/setup", {
    headers: BROWSER,
    data: { code, admin: { username: "intruder", password: "another long password" },
      basics: { app_name: "X", timezone: "UTC", signup_mode: "open" }, steps: {} },
  });
  expect(again.status()).toBe(409);
  const signup = await page.request.post("/api/auth/signup", {
    headers: BROWSER, data: { username: "visitor", password: "another long password" },
  });
  expect(signup.status()).toBe(403);

  const stranger = await browser.newPage();
  await stranger.goto(page.url().replace(/#.*$/, "#/setup"));
  await expect(stranger.getByRole("heading", { name: "Portfolio admin" })).toBeVisible();
  await expect(stranger).toHaveURL(/\/admin\/#\/$/);
  await stranger.getByLabel("Username").fill(ADMIN.username);
  await stranger.getByLabel("Password").fill(ADMIN.password);
  await stranger.getByRole("button", { name: "Sign in" }).click();
  await expect(stranger.getByText(`Signed in as ${ADMIN.username}`)).toBeVisible();
  await stranger.close();
});

test("setup reset --keep-data hands the site back to the wizard, and the admin takes over the old account",
  async ({ page }) => {
    test.skip(!root(), "needs the setup project's own server");
    execFileSync("uv", ["run", "--no-sync", "portfolio", "setup", "reset", "--keep-data"], {
      cwd: join(import.meta.dirname, "../../.."),
      env: { ...process.env, PORTFOLIO_ROOT: root(), PORTFOLIO_ENV: "dev", PORTFOLIO_USE_LOCAL_CONFIG: "false" },
      stdio: ["ignore", "ignore", "inherit"], // the new code stays out of the test log
    });
    expect(await (await page.request.get("/api/setup")).json()).toMatchObject({ needed: true });
    const code = readFileSync(codeFile(), "utf-8").trim();

    await page.goto("/setup");
    await page.getByRole("textbox", { name: "Setup code" }).fill(code);
    await page.getByRole("button", { name: "Next" }).click();

    // The old admin is offered, picked, and its name filled in.
    await expect(page.getByText("Existing data found")).toBeVisible();
    await expect(page.getByRole("radio", { name: `Take over ${ADMIN.username} (admin)` })).toBeChecked();
    await expect(page.getByRole("textbox", { name: "Username" })).toHaveValue(ADMIN.username);
    await page.getByText("Start fresh", { exact: true }).click(); // the input itself is styled out of sight
    await expect(page.getByRole("textbox", { name: "Username" })).toHaveValue("");
    await page.getByText(`Take over ${ADMIN.username} (admin)`, { exact: true }).click();
    await expect(page.getByRole("textbox", { name: "Username" })).toHaveValue(ADMIN.username);
    const replacement = "a different long password";
    await page.locator("input[name=password]").fill(replacement);
    await page.locator("input[name=confirm]").fill(replacement);
    await snap(page, "5-takeover");
    await page.getByRole("button", { name: "Next" }).click();
    await page.getByRole("button", { name: "Next" }).click(); // the site's name and time zone, as they were
    await page.getByRole("button", { name: "Finish setup" }).click(); // GitHub left empty: skipped

    await expect(page.getByText(`Signed in as ${ADMIN.username}`)).toBeVisible({ timeout: 20_000 });
    const profile = await (await page.request.get("/api/site/profile")).json();
    expect(profile.github_username).toBe("octocat"); // the content stayed
    expect(await (await page.request.get("/api/auth/status")).json()).toMatchObject({ users: true, setup: false });
  });
