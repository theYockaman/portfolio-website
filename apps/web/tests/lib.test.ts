import { describe, expect, it } from "vitest";
import { DATE_PATTERN, blankValues, bytes, commaList, hasFill, lines, matchHint, move, passwordScore, plural, route, slugify,
  strengthHint, timeZones } from "../src/lib";

describe("lib", () => {
  it("splits lines and comma lists, dropping blanks", () => {
    expect(lines(" one \n\n two\n")).toEqual(["one", "two"]);
    expect(commaList("Python, FastAPI\nReact,,")).toEqual(["Python", "FastAPI", "React"]);
  });

  it("makes URL slugs", () => {
    expect(slugify("Cycle counts (v2)")).toBe("cycle-counts-v2");
    expect(slugify("  Résumé tools!  ")).toBe("resume-tools");
    expect(slugify("x".repeat(80))).toHaveLength(60);
  });

  it("formats sizes", () => {
    expect(bytes(512)).toBe("512 B");
    expect(bytes(2048)).toBe("2 KB");
    expect(bytes(3 * 1024 * 1024)).toBe("3.0 MB");
  });

  it("spots placeholders", () => {
    expect(hasFill("Saved {{fill: N hours}} a week")).toBe(true);
    expect(hasFill("Saved 4 hours a week")).toBe(false);
  });

  it("moves items without changing the original", () => {
    const items = ["a", "b", "c"];
    expect(move(items, 0, 2)).toEqual(["b", "c", "a"]);
    expect(move(items, 0, -1)).toBe(items);
    expect(items).toEqual(["a", "b", "c"]);
  });

  it("splits hash routes", () => {
    expect(route("#/projects/3")).toEqual(["projects", "3"]);
    expect(route("")).toEqual([]);
  });

  it("checks dates the way the API does", () => {
    const date = new RegExp(`^(?:${DATE_PATTERN})$`);
    expect(date.test("2020")).toBe(true);
    expect(date.test("2020-09")).toBe(true);
    expect(date.test("2020-13")).toBe(false);
    expect(date.test("Sep 2020")).toBe(false);
  });

  it("counts nouns", () => {
    expect(plural(1, "change")).toBe("1 change");
    expect(plural(3, "change")).toBe("3 changes");
  });
});

describe("setup wizard hints", () => {
  it("scores length and variety, never below the minimum", () => {
    expect(passwordScore("short", 12)).toBe(0);
    expect(passwordScore("abcdefghijkl", 12)).toBe(1);
    expect(passwordScore("aaaaaaaaaaaaaaaaaaaaaaaa", 12)).toBe(1);
    expect(passwordScore("correct horse battery staple", 12)).toBe(4);
  });

  it("says how many characters are missing, then how strong it is", () => {
    expect(strengthHint("", 12)).toContain("At least 12 characters");
    expect(strengthHint("abcdefghijk", 12)).toBe("1 more character needed");
    expect(strengthHint("abc", 12)).toBe("9 more characters needed");
    expect(strengthHint("correct horse battery staple", 12)).toBe("Strength: Strong");
  });

  it("says whether the confirmation matches", () => {
    expect(matchHint("secret words", "")).toEqual({ text: "", ok: false });
    expect(matchHint("secret words", "secret")).toEqual({ text: "Keep typing…", ok: false });
    expect(matchHint("secret words", "secret wordz")).toEqual({ text: "Passwords don't match", ok: false });
    expect(matchHint("secret words", "secret words")).toEqual({ text: "Passwords match", ok: true });
  });

  it("counts an optional step as skipped only when everything is empty", () => {
    expect(blankValues({})).toBe(true);
    expect(blankValues({ username: "  ", notify: false })).toBe(true);
    expect(blankValues({ username: "octocat" })).toBe(false);
    expect(timeZones("Mars/Olympus")).toContain("Mars/Olympus");
  });
});
