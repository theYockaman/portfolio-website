import type { Locator, Page } from "@playwright/test";
import { ADMIN, expect, test, unique } from "./fixtures";

/** Tick a ui-kit checkbox or switch the way a person does, by its label (the input itself is visually hidden). */
async function tick(page: Page, label: string | RegExp, role: "checkbox" | "switch" = "checkbox"): Promise<Locator> {
  const named = page.getByRole(role, { name: label, exact: typeof label === "string" });
  const input = named.last();
  if (!(await input.isChecked())) await page.locator("label").filter({ has: named }).last().click();
  await expect(input).toBeChecked();
  return input;
}

test.describe("signed out", () => {
  test.use({ as: null });

  test("the admin asks for a sign-in", async ({ page }) => {
    await page.goto("/admin/");
    await page.getByLabel("Username").fill(ADMIN.username);
    await page.getByLabel("Password").fill(ADMIN.password);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  });
});

test("the overview lists what is still to fill in", async ({ page }) => {
  await page.goto("/admin/");
  await expect(page.getByText("your résumé PDF")).toBeVisible();
});

// These save the whole profile (links included), so they take turns: in parallel, one save could undo another's.
test.describe("profile edits", () => {
  test.describe.configure({ mode: "serial" });

  test("editing the profile changes the public site", async ({ page }) => {
    const availability = unique("Open to roles");
    await page.goto("/admin/#/profile");
    await page.getByLabel("Availability").fill(availability);
    await page.getByRole("button", { name: "Save" }).first().click();
    await expect(page.getByText(/saved/i).first()).toBeVisible();
    await page.goto("/");
    await expect(page.getByText(availability)).toBeVisible();
  });

  test("turning on open to work shows the roles and a booking link on the site", async ({ page }) => {
    const role = unique("Platform engineer");
    await page.goto("/admin/#/profile");
    await expect(page.getByLabel("Roles I'm open to")).toBeVisible();
    await tick(page, "Show that I'm open to work", "switch");
    await page.getByLabel("Roles I'm open to").fill(role);
    await tick(page, "Remote");
    await page.getByLabel("Scheduling link").fill("https://cal.example/e2e");
    await page.getByRole("button", { name: "Save" }).first().click();
    await expect(page.getByText(/saved/i).first()).toBeVisible();
    await page.goto("/");
    await expect(page.locator(".hero").getByText(`Open to ${role}`)).toBeVisible();
    await expect(page.locator(".hero").getByRole("link", { name: "Book a call" })).toHaveAttribute("href", "https://cal.example/e2e");
    await expect(page.locator(".hero").getByRole("link", { name: "Hire me" })).toBeVisible();
  });

  test("a social profile without a public feed says it stays a link", async ({ page }) => {
    await page.goto("/admin/#/social");
    await page.getByRole("button", { name: "Add profile" }).click();
    await page.getByLabel("Address").last().fill("https://www.linkedin.com/in/e2e-example");
    await tick(page, "Show my latest posts");
    await page.getByRole("button", { name: "Save" }).first().click();
    await expect(page.getByText("Profiles saved")).toBeVisible();
    await expect(page.getByText("LinkedIn has no public feed; it stays a link.")).toBeVisible();
    await page.goto("/");
    await expect(page.locator(".hero .socials a[href='https://www.linkedin.com/in/e2e-example']")).toBeVisible();
  });
});
