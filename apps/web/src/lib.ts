/** Small helpers the pages share. No React, so they're easy to test. */

import type { Certification, Education, Experience, Media, Post, Project, SkillGroup } from "./api";

/** One entry per non-empty line. */
export function lines(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

/** Comma- or line-separated entries. */
export function commaList(text: string): string[] {
  return text
    .split(/[,\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

/** A title as a URL slug: "Cycle counts (v2)" -> "cycle-counts-v2". */
export function slugify(title: string): string {
  return title
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60);
}

/** "1.2 MB" and friends. */
export function bytes(size: number): string {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(0)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

/** Whether text still holds a `{{fill: ...}}` placeholder. */
export function hasFill(text: string): boolean {
  return /\{\{\s*fill:/.test(text);
}

/** Move the item at `from` to `to`, returning a new array. */
export function move<T>(items: T[], from: number, to: number): T[] {
  if (to < 0 || to >= items.length || from === to) return items;
  const copy = items.slice();
  const [item] = copy.splice(from, 1);
  copy.splice(to, 0, item as T);
  return copy;
}

/** The current hash route, split: "#/projects/3" -> ["projects", "3"]. */
export function route(hash: string): string[] {
  return hash.replace(/^#\/?/, "").split("/").filter(Boolean);
}

export const blankProject = (): Project => ({
  slug: "",
  title: "",
  kind: "engineering",
  featured: false,
  visible: true,
  sort: 0,
  summary: "",
  problem: "",
  built: "",
  result: "",
  tech: [],
  repo_url: "",
  repo_public: false,
  live_url: "",
  images: [],
});

export const blankExperience = (): Experience => ({
  company: "",
  role: "",
  location: "",
  start: "",
  end: "",
  summary: "",
  wins: [],
  tech: [],
  sort: 0,
});

export const blankEducation = (): Education => ({ school: "", degree: "", start: "", end: "", notes: "", sort: 0 });

export const blankCertification = (): Certification => ({
  name: "",
  authority: "",
  url: "",
  issued: "",
  expires: "",
  sort: 0,
});

export const blankMedia = (): Media => ({ url: "", title: "", note: "", visible: true, sort: 0 });

/** "YYYY" or "YYYY-MM" (or empty), as the API takes dates. */
export const DATE_PATTERN = String.raw`\d{4}(-(0[1-9]|1[0-2]))?`;

/** A count with its noun: plural(1, "change") -> "1 change". */
export function plural(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? "" : "s"}`;
}

export const blankSkills = (): SkillGroup => ({ name: "", skills: [], levels: {}, sort: 0 });

export const blankPost = (): Post => ({ slug: "", title: "", summary: "", body: "", published: false });

export const KIND_LABELS: Record<Project["kind"], string> = {
  case_study: "Work case study",
  ai: "AI and automation",
  engineering: "Engineering",
  other: "Other",
};

/** Hints while choosing a password. Only hints: the server's `[auth] min_password_length` is what counts. */
export type Strength = 0 | 1 | 2 | 3 | 4;
export const STRENGTH_LABELS: Record<Strength, string> = { 0: "Too short", 1: "Weak", 2: "Fair", 3: "Good", 4: "Strong" };

/** 0 (shorter than `min`) to 4, from length and how many kinds of character it uses. */
export function passwordScore(password: string, min: number): Strength {
  if (password.length < min) return 0;
  const kinds = [/[a-z]/, /[A-Z]/, /[0-9]/, /[^A-Za-z0-9]/].filter((kind) => kind.test(password)).length;
  let score = 1;
  if (password.length >= min + 4) score++;
  if (kinds >= 3 || password.length >= min + 8) score++;
  if (password.length >= 20 && kinds >= 2) score++;
  if (/^(.)\1+$/.test(password)) score = 1; // one character repeated is never strong
  return Math.min(score, 4) as Strength;
}

/** What to say under the password: how many more characters, or how strong it is. */
export function strengthHint(password: string, min: number): string {
  if (password.length === 0) return `At least ${min} characters. A few unrelated words work well.`;
  if (password.length < min) return `${plural(min - password.length, "more character")} needed`;
  return `Strength: ${STRENGTH_LABELS[passwordScore(password, min)]}`;
}

/** What to say under the confirmation: nothing until typed, then whether it matches. */
export function matchHint(password: string, confirm: string): { text: string; ok: boolean } {
  if (confirm.length === 0) return { text: "", ok: false };
  if (password === confirm) return { text: "Passwords match", ok: true };
  if (password.startsWith(confirm)) return { text: "Keep typing…", ok: false };
  return { text: "Passwords don't match", ok: false };
}

/** Every IANA time zone this browser knows, with the ones in `must` included, sorted. */
export function timeZones(...must: string[]): string[] {
  const intl = Intl as unknown as { supportedValuesOf?: (key: string) => string[] };
  const known = intl.supportedValuesOf?.("timeZone") ?? [];
  return [...new Set([...known, ...must.filter(Boolean)])].sort();
}

/** Whether a setup step's values are all empty, so an optional step counts as skipped. */
export function blankValues(values: Record<string, unknown>): boolean {
  return Object.values(values).every((value) => value === undefined || value === false
    || (typeof value === "string" && value.trim() === ""));
}
