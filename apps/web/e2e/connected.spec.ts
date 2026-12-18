/** The LinkedIn import, the GitHub page and the new content types, end to end. GitHub itself is never called. */

import { crc32 } from "node:zlib";
import { expect, test, unique } from "./fixtures";

/** A minimal zip (stored, no compression) holding `files`: enough for the importer, no zip library needed. */
function zip(files: Record<string, string>): Buffer {
  const locals: Buffer[] = [];
  const centrals: Buffer[] = [];
  let offset = 0;
  for (const [name, text] of Object.entries(files)) {
    const data = Buffer.from(text, "utf8");
    const path = Buffer.from(name, "utf8");
    const crc = crc32(data);
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(20, 4);
    local.writeUInt32LE(crc, 14);
    local.writeUInt32LE(data.length, 18);
    local.writeUInt32LE(data.length, 22);
    local.writeUInt16LE(path.length, 26);
    const central = Buffer.alloc(46);
    central.writeUInt32LE(0x02014b50, 0);
    central.writeUInt16LE(20, 4);
    central.writeUInt16LE(20, 6);
    central.writeUInt32LE(crc, 16);
    central.writeUInt32LE(data.length, 20);
    central.writeUInt32LE(data.length, 24);
    central.writeUInt16LE(path.length, 28);
    central.writeUInt32LE(offset, 42);
    locals.push(local, path, data);
    centrals.push(central, path);
    offset += local.length + path.length + data.length;
  }
  const directory = Buffer.concat(centrals);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(Object.keys(files).length, 8);
  end.writeUInt16LE(Object.keys(files).length, 10);
  end.writeUInt32LE(directory.length, 12);
  end.writeUInt32LE(offset, 16);
  return Buffer.concat([...locals, directory, end]);
}

test("a LinkedIn export is previewed, then imported, and shows on the site", async ({ page }) => {
  const company = unique("Acme Freight");
  const school = unique("State University");
  const archive = zip({
    "Export/Positions.csv": `Company Name,Title,Description,Location,Started On,Finished On\n"${company}",Systems Analyst,"Ran the TMS.\n• Cut tender time 40%",,Jan 2021,\n`,
    "Export/Education.csv": `School Name,Start Date,End Date,Notes,Degree Name,Activities\n"${school}",2016,2020,,B.S. Engineering,\n`,
  });
  await page.goto("/admin/#/import");
  await page.getByLabel("LinkedIn export zip").setInputFiles({ name: "linkedin.zip", mimeType: "application/zip", buffer: archive });
  await expect(page.getByRole("link", { name: `Systems Analyst · ${company}` })).toBeVisible();
  await expect(page.getByText("New: 2")).toBeVisible();
  await page.getByRole("button", { name: "Import 2 changes" }).click();
  await expect(page.getByText(/Polish the wording/)).toBeVisible();

  await page.goto("/");
  await expect(page.getByText(company)).toBeVisible();
  await expect(page.getByRole("heading", { name: school })).toBeVisible();
  await expect(page.getByText("Cut tender time 40%")).toBeVisible();
});

test("a file that isn't an export is refused", async ({ page }) => {
  await page.goto("/admin/#/import");
  await page.getByLabel("LinkedIn export zip").setInputFiles({ name: "notes.zip", mimeType: "application/zip", buffer: Buffer.from("nope") });
  await expect(page.getByText(/isn't a zip file/)).toBeVisible();
});

test("certifications and media are edited like the rest, and show on the site", async ({ page }) => {
  const cert = unique("Cloud Practitioner");
  await page.goto("/admin/#/certifications/new");
  await page.getByRole("textbox", { name: "Name", exact: true }).fill(cert);
  await page.getByLabel("Issued by").fill("Example Cloud");
  await page.getByLabel("Issued", { exact: true }).fill("2024-03");
  await page.getByRole("button", { name: "Save" }).first().click();
  await expect(page).toHaveURL(/#\/certifications\/\d+$/);   // a new item opens at its id once saved

  const talk = unique("A talk on cycle counts");
  await page.goto("/admin/#/media/new");
  await page.getByRole("textbox", { name: "Link", exact: true }).fill("https://www.youtube.com/watch?v=dQw4w9WgXcQ");
  await page.getByLabel("Title", { exact: true }).fill(talk);
  await page.getByRole("button", { name: "Save" }).first().click();
  await expect(page).toHaveURL(/#\/media\/\d+$/);

  await page.goto("/");
  await expect(page.getByRole("link", { name: cert })).toHaveCount(0);   // no credential link given
  await expect(page.getByRole("heading", { name: cert })).toBeVisible();
  await expect(page.locator('iframe[src="https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"]').first()).toBeAttached();
  await expect(page.getByRole("link", { name: talk })).toBeVisible();
});

test("profiles show as icon links with rel=me", async ({ page }) => {
  await page.goto("/");
  const github = page.getByRole("list", { name: "Elsewhere" }).getByRole("link", { name: "GitHub" });
  await expect(github).toHaveAttribute("rel", /\bme\b/);
  await expect(github.locator("svg")).toBeAttached();
  const sameAs = await page.locator('script[type="application/ld+json"]').first().textContent();
  const graph: { "@type": string; sameAs?: string[] }[] = JSON.parse(sameAs ?? "{}")["@graph"] ?? [];
  expect(graph.find((item) => item["@type"] === "Person")?.sameAs).toContain("https://github.com/theYockaman");
});

test("the GitHub page shows the username and asks for a refresh", async ({ page }) => {
  await page.goto("/admin/#/github");
  await expect(page.getByLabel("GitHub username")).toHaveValue("theYockaman");
  await expect(page.getByRole("button", { name: "Refresh now" })).toBeEnabled();
  await expect(page.getByText("Not fetched yet")).toBeVisible();
});
