import { expect, test } from "./fixtures";

test.use({ as: null });

test("the first screen has the name, pitch, résumé and contact", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.locator(".pitch")).toBeVisible();
  await expect(page.locator(".hero").getByRole("link", { name: /résumé/i })).toBeInViewport();
  await expect(page.locator(".hero").getByRole("link", { name: /^(Contact me|Hire me)$/ })).toBeInViewport();
});

test("the page fits a phone without sideways scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await expect(page.getByRole("navigation", { name: "Sections" }).getByRole("link", { name: "Work" })).toBeVisible();
});

test("the résumé page is made from the content and prints without the site around it", async ({ page }) => {
  await page.goto("/cv");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Experience" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Print or save as PDF" })).toBeVisible();
  await page.emulateMedia({ media: "print" });
  await expect(page.locator(".topbar")).toBeHidden();
  await expect(page.getByRole("button", { name: "Print or save as PDF" })).toBeHidden();
});

test("a project page has plain share links", async ({ page }) => {
  await page.goto("/");
  await page.locator("#work").getByRole("link", { name: /Read the case study/ }).first().click();
  const linkedin = page.getByRole("link", { name: "Share on LinkedIn" });
  await expect(linkedin).toHaveAttribute("href", /^https:\/\/www\.linkedin\.com\/sharing\/share-offsite\/\?url=/);
  await expect(page.getByRole("link", { name: "Share on Bluesky" })).toHaveAttribute("href", /^https:\/\/bsky\.app\/intent\/compose/);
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
