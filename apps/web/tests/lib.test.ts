import { describe, expect, it } from "vitest";
import { bytes, commaList, hasFill, lines, move, route, slugify } from "../src/lib";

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
});
