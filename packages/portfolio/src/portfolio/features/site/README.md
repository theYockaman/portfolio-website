# site

The portfolio's content and its public pages. Everything a visitor sees comes from here, and everything is edited
in the admin (`apps/web`) through `/api/site`.

## Content

| Table | What |
| --- | --- |
| `site_profile` | One row: name, headline (`pitch`), roles, availability, location, email, links (your profiles elsewhere; each may show its latest posts), about, what you're focused on now, interests outside work, the "open to work" switch with roles and remote/hybrid/on-site, a scheduling link, accent color (empty: ui-kit's), photo, résumé, search description, GitHub username and hidden repositories. |
| `site_projects` | Projects: `kind` (`case_study`, `ai`, `engineering`, `other`), `featured`, `visible`, summary, problem, built, result, tech, repo and live links, screenshots. |
| `site_experience` | Jobs: company, role, dates (`YYYY-MM`), summary, wins, tech. |
| `site_education` | Schools: school, degree, dates (`YYYY` or `YYYY-MM`), notes. |
| `site_certifications` | Licenses and certifications: name, issuer, credential link, issued, expires. |
| `site_skill_groups` | Named groups of skills, each skill with an optional level (expert, advanced, working, learning). |
| `site_media` | Videos and posts to show: link, title, note. YouTube and Vimeo play in place. |
| `site_imports` | What each LinkedIn import last said about each item, so re-imports keep your edits. |
| `site_github_cache` | The last good GitHub data for the profile's username, and the last error. |
| `site_feed_cache` | The last good posts from each social feed a profile link shows, and the last error. |
| `site_posts` | Blog posts. The blog stays hidden until one is published. |
| `site_uploads` | Uploaded files (images and PDFs) in `var/uploads`. |

Text fields take a small, safe Markdown (paragraphs, lists, quotes, `**bold**`, `*italic*`, `` `code` ``, links
to `http(s)`/`mailto` only; HTML is escaped). A placeholder `{{fill: what to write}}` renders highlighted on the site
and shows in `/api/site/placeholders`, the admin's checklist.

## LinkedIn, GitHub and other profiles

- **LinkedIn** ([linkedin.py](linkedin.py)): reads the data export zip, nothing else (no API, no scraping).
  `POST /api/site/linkedin` with the zip as the body previews; `?apply=true` imports. A field still holding what
  LinkedIn said last time takes LinkedIn's new text; a field you changed is kept and reported as a conflict
  (`overwrite_edited=true` replaces it); an item you deleted stays deleted. Steps for the user:
  [docs/linkedin-import.md](../../../../../../docs/linkedin-import.md).
- **GitHub** ([github.py](github.py), [integrations/github](../../integrations/github/README.md)): public
  repositories by REST (no token needed); pinned repositories and the contribution calendar by GraphQL when
  `[github] token` is set. Stored in `site_github_cache` by `site.github_refresh` (hourly) or
  `POST /api/site/github/refresh`; pages only read the cache, and keep the last good data when GitHub fails.
  Private repositories are never shown, even with a token that can see them.
- **Social feeds** ([feeds.py](feeds.py), [integrations/feeds](../../integrations/feeds/README.md)): a profile
  link with "Show my latest posts" ticked shows its newest public posts in the Activity section, when its platform
  has a public feed: Bluesky (its public API), Mastodon (`/@name.rss`), DEV, Medium, Hashnode and Substack (RSS),
  YouTube (`/channel/UC…` links), or any RSS or Atom address given as the link's feed address. LinkedIn,
  Instagram and X have no public feed, so they stay links: nothing is scraped and nothing signs in.
  `site.feeds_refresh` (hourly) or `POST /api/site/feeds/refresh` reads them into `site_feed_cache`; pages only
  read the cache and keep the last good posts when a feed is down. Feed text is reduced to plain text and only
  http(s) links are kept.
- **Profiles and media** ([social.py](social.py), [icons.py](icons.py)): a profile link's platform comes from its
  host and shows as that platform's icon (simple-icons, CC0), with `rel="me"`. Media links embed only as
  privacy-mode YouTube or Vimeo players built from the video id; `POST /api/site/media/lookup` fills in a title
  from the platform's keyless oEmbed, keeping text only.

## Public pages

Server-rendered with Jinja2 (`templates/`), styled by `static/site.css` on ui-kit's tokens only (no raw colors;
light and dark follow ui-kit's palettes, and a profile accent replaces ui-kit's), laid out like ui-kit's
`PortfolioPage`: a sticky bar, the first screen, then sections on alternating surfaces. One small script
(`static/site.js`: theme switch, section highlight, "Copy link", "Print", contact form); everything works without
it. No login, no third-party scripts, no trackers.

| Path | What |
| --- | --- |
| `/` | Everything: the first screen (headline, roles, an "Open to …" badge, Hire me / Résumé / Book a call, profile icons, facts counted from the content, a Now card), your story and interests, selected work with outcomes, experience timeline, skills with levels and the years and projects that back them, education and certifications, all projects, Activity (GitHub and live social posts), media, writing (once there are posts), contact. Empty sections are left out. |
| `/projects/<slug>` | One project in full, with share links. |
| `/blog`, `/blog/<slug>` | Published posts only, with share links; 404 until the first is published. |
| `/resume` | Redirects to the uploaded résumé PDF, or to `/cv` when there isn't one. |
| `/cv` | A one-page résumé made from the content: summary, experience, selected projects, skills, education. Prints (or saves as PDF) without the site around it. |
| `/uploads/<name>`, `/static/<name>` | Files, with long cache lifetimes. Pages link static files with `?v=<content hash>`. |
| `/sitemap.xml`, `/robots.txt`, `/favicon.ico` | For search engines and browsers. |

Canonical links, Open Graph and the sitemap use `[site] public_url` (the domain in production). Every page has
Open Graph and Twitter cards and a JSON-LD graph: the `Person` (name, headline, photo, location, profiles as
`sameAs`, skills as `knowsAbout`, current employer, schools) plus the page's own `CreativeWork` or `BlogPosting`.
The sitemap lists every page with its last change.

Share links on projects and posts are plain links to each network's share page (LinkedIn, X, Bluesky, Reddit,
Hacker News, email) plus "Copy link": no scripts or buttons load from those networks.

## Admin API (`/api/site`, admins only)

- `GET`/`PUT /profile`
- `GET /feeds` (each profile link: does it show posts, where from, the last read), `POST /feeds/refresh`
- `/projects`, `/experience`, `/education`, `/certifications`, `/skills`, `/media`, `/posts`: `GET` (list), `POST` (create), `POST /reorder` (ids in order),
  `GET`/`PUT`/`DELETE /<id>`
- `GET /uploads`, `POST /uploads?filename=<name>` (the raw file as the body), `DELETE /uploads/<name>`. Images
  (PNG, JPEG, GIF, WebP) and PDFs only, checked by content, up to `[site] upload_max_mb`.
- `POST /linkedin[?apply=true&overwrite_edited=true]` (the export zip as the body), `GET /github`,
  `POST /github/refresh`, `POST /media/lookup` (`{url}`).
- `GET /placeholders`: what's still to fill in. `GET /export`: all content as JSON (the seed file's format).

Every change is in the audit log.

## Starter content

`uv run portfolio site seed` loads [content/site/seed.json](../../../../../../content/site/seed.json) and its
images into an empty site (`--replace` clears every collection and the import records first).
`portfolio site export [file]` writes the current content in the same format.

## Folder contents

- [models.py](models.py), [service.py](service.py) - The tables, and `SiteService` with the validation.
- [routes.py](routes.py) - The admin API. [public.py](public.py) - The public pages.
- [markdown.py](markdown.py) - The Markdown subset. [uploads.py](uploads.py) - Storing and checking files.
- [seed.py](seed.py) - Loading and exporting content. [jobs.py](jobs.py) - `site.archive_uploads`, a daily
  `uploads-<time>.tar.gz` in `var/backups`, and `site.github_refresh` and `site.feeds_refresh`, hourly.
- [feeds.py](feeds.py) - Which profile links have a public feed, the feed cache and its view.
- [linkedin.py](linkedin.py) - The LinkedIn import. [github.py](github.py) - The GitHub cache and its view.
- [social.py](social.py) - Platforms, icons, embeds, oEmbed. [icons.py](icons.py) - The icons' path data.
- [setup_steps.py](setup_steps.py) - The setup wizard's optional GitHub step: the username goes on the profile.
- [templates/](templates/), [static/](static/) - The public pages' HTML, CSS and script.
