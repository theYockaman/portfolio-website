import { expect, test } from "./fixtures";

test.use({ as: null });

test("the first screen has the name, pitch, résumé and contact", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.locator(".pitch")).toBeVisible();
  await expect(page.getByRole("link", { name: /Download résumé/ })).toBeInViewport();
  await expect(page.getByRole("link", { name: "Contact me" })).toBeInViewport();
});

test("work, experience, skills and projects are on the page", async ({ page }) => {
  await page.goto("/");
  for (const id of ["work", "experience", "skills", "projects", "contact"]) {
    await expect(page.locator(`#${id}`)).toHaveCount(1);
  }
  await page.locator("#work").getByRole("link", { name: /Read the case study/ }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { name: "The problem" })).toBeVisible();
});

test("the theme switch remembers the choice", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");
  await page.getByRole("button", { name: "Switch to dark theme" }).first().click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});

test("a visitor can send a message", async ({ page }) => {
  await page.goto("/#contact");
  await page.getByLabel("Name").fill("E2E visitor");
  await page.getByLabel("Email").fill("visitor@example.com");
  await page.getByLabel("Message").fill("Hello from the end-to-end tests.");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByRole("status")).toContainText("on its way");
});

test("search engines get a sitemap and robots.txt", async ({ request }) => {
  const sitemap = await request.get("/sitemap.xml");
  expect(sitemap.ok()).toBe(true);
  expect(await sitemap.text()).toContain("/projects/");
  expect((await request.get("/robots.txt")).ok()).toBe(true);
});
