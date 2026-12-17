import { ADMIN, expect, test, unique } from "./fixtures";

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

test("editing the profile changes the public site", async ({ page }) => {
  const availability = unique("Open to roles");
  await page.goto("/admin/#/profile");
  await page.getByLabel("Availability").fill(availability);
  await page.getByRole("button", { name: "Save" }).first().click();
  await expect(page.getByText(/saved/i).first()).toBeVisible();
  await page.goto("/");
  await expect(page.getByText(availability)).toBeVisible();
});

test("the overview lists what is still to fill in", async ({ page }) => {
  await page.goto("/admin/");
  await expect(page.getByText("your résumé PDF")).toBeVisible();
});
