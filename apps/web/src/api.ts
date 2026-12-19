/**
 * The admin's only way to the API. Same origin as the API, so sign-in is the HttpOnly session cookie; every request
 * also sends `X-Requested-With: portfolio`, which the API requires before a cookie may change anything. A 401 tells
 * the app to show the sign-in page again.
 */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const signedOut = new Set<() => void>();

/** Run `listener` whenever a request comes back 401 (signed out, or the session ran out). */
export function onSignedOut(listener: () => void): () => void {
  signedOut.add(listener);
  return () => signedOut.delete(listener);
}

/** The message in an error answer: FastAPI's `detail` (a string, or the first validation problem). */
export function errorMessage(data: unknown, status: number): string {
  const detail = (data as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) {
    const loc = Array.isArray(detail[0].loc) ? detail[0].loc.filter((p: unknown) => p !== "body").join(".") : "";
    const msg = String(detail[0].msg).replace(/^Value error, /, "");
    return loc ? `${loc}: ${msg}` : msg;
  }
  return `Request failed (${status})`;
}

export async function request<T>(path: string, init: { method?: string; body?: unknown; raw?: Blob } = {}): Promise<T> {
  const headers: Record<string, string> = { "X-Requested-With": "portfolio" };
  let body: BodyInit | undefined;
  if (init.raw) {
    body = init.raw;
    headers["Content-Type"] = init.raw.type || "application/octet-stream";
  } else if (init.body !== undefined) {
    body = JSON.stringify(init.body);
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(path, { method: init.method ?? "GET", headers, credentials: "same-origin", body });
  const type = res.headers.get("content-type") ?? "";
  const data = res.status === 204 ? null : type.includes("json") ? await res.json() : await res.text();
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/api/auth/")) signedOut.forEach((listener) => listener());
    throw new ApiError(res.status, errorMessage(data, res.status));
  }
  return data as T;
}

// What the API sends and takes (packages/portfolio/src/portfolio/features/site/service.py and contact/service.py).

export interface User {
  id: number;
  username: string;
  role: string;
}

export interface Link {
  label: string;
  url: string;
  /** Show this profile's latest public posts on the site (when its platform has a public feed). */
  feed?: boolean;
  /** An RSS or Atom address to read instead of the one worked out from the link. */
  feed_url?: string;
}

export interface Interest {
  title: string;
  note: string;
}

export type WorkMode = "remote" | "hybrid" | "onsite";
export type SkillLevel = "expert" | "advanced" | "working" | "learning";

export interface FeedStatus {
  label: string;
  url: string;
  platform: string;
  feed: boolean;
  supported: boolean;
  source: string;
  reason: string;
  fetched_at: string | null;
  error: string;
  count: number;
}

export interface Image {
  src: string;
  alt: string;
}

export interface Profile {
  name: string;
  pitch: string;
  roles: string[];
  location: string;
  email: string;
  availability: string;
  about: string;
  links: Link[];
  photo: string | null;
  resume: string | null;
  accent: string;
  seo_description: string;
  github_username: string;
  github_hidden: string[];
  open_to_work: boolean;
  open_roles: string[];
  work_modes: WorkMode[];
  scheduling_url: string;
  focus: string;
  interests: Interest[];
}

export type Kind = "case_study" | "ai" | "engineering" | "other";

export interface Project {
  id?: number;
  slug: string;
  title: string;
  kind: Kind;
  featured: boolean;
  visible: boolean;
  sort: number;
  summary: string;
  problem: string;
  built: string;
  result: string;
  tech: string[];
  repo_url: string;
  repo_public: boolean;
  live_url: string;
  images: Image[];
}

export interface Experience {
  id?: number;
  company: string;
  role: string;
  location: string;
  start: string;
  end: string;
  summary: string;
  wins: string[];
  tech: string[];
  sort: number;
}

export interface SkillGroup {
  id?: number;
  name: string;
  skills: string[];
  levels: Partial<Record<string, SkillLevel>>;
  sort: number;
}

export interface Education {
  id?: number;
  school: string;
  degree: string;
  start: string;
  end: string;
  notes: string;
  sort: number;
}

export interface Certification {
  id?: number;
  name: string;
  authority: string;
  url: string;
  issued: string;
  expires: string;
  sort: number;
}

export interface Media {
  id?: number;
  url: string;
  title: string;
  note: string;
  visible: boolean;
  sort: number;
}

export interface Post {
  id?: number;
  slug: string;
  title: string;
  summary: string;
  body: string;
  published: boolean;
  published_at?: string | null;
}

export interface Upload {
  id: number;
  name: string;
  original: string;
  content_type: string;
  size: number;
  created_at: string;
  url: string;
}

export interface Placeholder {
  where: string;
  what: string;
  link: string;
}

export interface Message {
  id: number;
  name: string;
  email: string;
  body: string;
  created_at: string;
  status: "pending" | "sent" | "stored" | "failed";
  via: string | null;
  attempts: number;
  last_error: string | null;
  read: boolean;
}

export interface ContactStatus {
  webhook: boolean;
  email: boolean;
  unread: number;
}

export type CollectionName = "projects" | "experience" | "education" | "certifications" | "skills" | "media" | "posts";
export interface Collections {
  projects: Project;
  experience: Experience;
  education: Education;
  certifications: Certification;
  skills: SkillGroup;
  media: Media;
  posts: Post;
}

/** What a LinkedIn import does (or would do) to one item. */
export interface ImportChange {
  collection: string;
  title: string;
  action: "add" | "update" | "unchanged" | "conflict" | "deleted";
  updated: string[];
  kept: string[];
  link: string;
}

export interface ImportResult {
  changes: ImportChange[];
  counts: Partial<Record<ImportChange["action"], number>>;
  applied: boolean;
}

export interface GitHubRepo {
  name: string;
  description: string;
  fork: boolean;
  archived: boolean;
}

export interface GitHubStatus {
  username: string;
  fetched_at: string | null;
  error: string;
  repos: GitHubRepo[];
  pinned: string[];
  has_calendar: boolean;
}

export interface Lookup {
  title: string;
  author: string;
  provider: string;
  embed: string | null;
}

/** Before anyone signs in: whether anyone can, and whether the setup wizard is open. */
export interface AuthStatus {
  users: boolean;
  setup: boolean;
  app_name: string;
  signup: "open" | "invite" | "off";
  min_password: number;
}

/** One input of a setup step a feature added (`setup_steps.py`). */
export interface SetupField {
  name: string;
  label: string;
  kind: "text" | "password" | "url" | "email" | "number" | "select" | "checkbox" | "textarea";
  required: boolean;
  help: string;
  placeholder: string;
  options: { value: string; label: string }[];
  default: string | boolean | null;
  secret: boolean;
}

export interface SetupStep {
  id: string;
  title: string;
  description: string;
  optional: boolean;
  fields: SetupField[];
}

export interface Basics {
  app_name: string;
  timezone: string;
  signup_mode: "open" | "invite" | "off";
}

export interface SetupInfo {
  needed: boolean;
  min_password?: number;
  defaults?: Basics;
  signup_modes?: string[];
  steps?: SetupStep[];
}

export interface StepResult {
  ok: boolean;
  message: string;
  field: string | null;
}

export type StepValues = Record<string, string | number | boolean | null>;

/** An account `portfolio setup reset --keep-data` disabled, which the new admin can take over with all it owns. */
export interface Takeover {
  id: number;
  username: string;
  role: string;
}

export const api = {
  status: () => request<AuthStatus>("/api/auth/status"),
  me: () => request<User>("/api/auth/me"),
  login: (username: string, password: string) =>
    request<{ user: User }>("/api/auth/login", { method: "POST", body: { username, password } }).then((r) => r.user),

  setup: () => request<SetupInfo>("/api/setup"),
  /** The old accounts the new admin can take over (empty on a new install); throws 403 for a wrong code. */
  setupCode: (code: string) =>
    request<{ takeover?: Takeover[] } | null>("/api/setup/code", { method: "POST", body: { code } })
      .then((r) => r?.takeover ?? []),
  setupCheck: (step: string, code: string, values: StepValues) =>
    request<StepResult>(`/api/setup/steps/${encodeURIComponent(step)}`, { method: "POST", body: { code, values } }),
  setupFinish: (body: { code: string; admin: { username: string; password: string; takeover: number | null };
    basics: Basics;
    steps: Record<string, StepValues | null> }) =>
    request<{ user: User }>("/api/setup", { method: "POST", body }).then((r) => r.user),
  logout: () => request<null>("/api/auth/logout", { method: "POST" }),
  changePassword: (current: string, next: string) =>
    request<null>("/api/auth/password", { method: "POST", body: { current, new: next } }),

  profile: () => request<Profile>("/api/site/profile"),
  saveProfile: (profile: Profile) => request<Profile>("/api/site/profile", { method: "PUT", body: profile }),

  list: <N extends CollectionName>(name: N) => request<Collections[N][]>(`/api/site/${name}`),
  get: <N extends CollectionName>(name: N, id: number) => request<Collections[N]>(`/api/site/${name}/${id}`),
  create: <N extends CollectionName>(name: N, item: Collections[N]) =>
    request<Collections[N]>(`/api/site/${name}`, { method: "POST", body: item }),
  replace: <N extends CollectionName>(name: N, id: number, item: Collections[N]) =>
    request<Collections[N]>(`/api/site/${name}/${id}`, { method: "PUT", body: item }),
  remove: (name: CollectionName, id: number) => request<null>(`/api/site/${name}/${id}`, { method: "DELETE" }),
  reorder: <N extends CollectionName>(name: N, ids: number[]) =>
    request<Collections[N][]>(`/api/site/${name}/reorder`, { method: "POST", body: { ids } }),

  uploads: () => request<Upload[]>("/api/site/uploads"),
  upload: (file: File) =>
    request<Upload>(`/api/site/uploads?filename=${encodeURIComponent(file.name)}`, { method: "POST", raw: file }),
  removeUpload: (id: number) => request<null>(`/api/site/uploads/${id}`, { method: "DELETE" }),
  placeholders: () => request<Placeholder[]>("/api/site/placeholders"),

  linkedin: (file: File, apply: boolean, overwriteEdited = false) =>
    request<ImportResult>(`/api/site/linkedin?apply=${apply}&overwrite_edited=${overwriteEdited}`,
      { method: "POST", raw: file }),
  feeds: () => request<FeedStatus[]>("/api/site/feeds"),
  feedsRefresh: () => request<FeedStatus[]>("/api/site/feeds/refresh", { method: "POST" }),
  github: () => request<GitHubStatus>("/api/site/github"),
  githubRefresh: () => request<GitHubStatus>("/api/site/github/refresh", { method: "POST" }),
  lookup: (url: string) => request<Lookup>("/api/site/media/lookup", { method: "POST", body: { url } }),

  contactStatus: () => request<ContactStatus>("/api/contact/status"),
  messages: () => request<Message[]>("/api/contact/messages"),
  markMessage: (id: number, read: boolean) =>
    request<Message>(`/api/contact/messages/${id}`, { method: "PATCH", body: { read } }),
  retryMessage: (id: number) => request<Message>(`/api/contact/messages/${id}/retry`, { method: "POST" }),
  removeMessage: (id: number) => request<null>(`/api/contact/messages/${id}`, { method: "DELETE" }),
};
