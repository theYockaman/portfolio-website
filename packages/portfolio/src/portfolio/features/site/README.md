# site

The portfolio's content and its public pages. Everything a visitor sees comes from here, and everything is edited
in the admin (`apps/web`) through `/api/site`.

## Content

| Table | What |
| --- | --- |
| `site_profile` | One row: name, pitch, roles, availability, location, email, links (your profiles elsewhere), about, accent color, photo, résumé, search description, GitHub username and hidden repositories. |
| `site_projects` | Projects: `kind` (`case_study`, `ai`, `engineering`, `other`), `featured`, `visible`, summary, problem, built, result, tech, repo and live links, screenshots. |
| `site_experience` | Jobs: company, role, dates (`YYYY-MM`), summary, wins, tech. |
| `site_education` | Schools: school, degree, dates (`YYYY` or `YYYY-MM`), notes. |
| `site_certifications` | Licenses and certifications: name, issuer, credential link, issued, expires. |
| `site_skill_groups` | Named groups of skills. |
| `site_media` | Videos and posts to show: link, title, note. YouTube and Vimeo play in place. |
| `site_imports` | What each LinkedIn import last said about each item, so re-imports keep your edits. |
| `site_github_cache` | The last good GitHub data for the profile's username, and the last error. |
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
- **Profiles and media** ([social.py](social.py), [icons.py](icons.py)): a profile link's platform comes from its
  host and shows as that platform's icon (simple-icons, CC0), with `rel="me"`. Media links embed only as
  privacy-mode YouTube or Vimeo players built from the video id; `POST /api/site/media/lookup` fills in a title
  from the platform's keyless oEmbed, keeping text only.

## Public pages

Server-rendered with Jinja2 (`templates/`), styled by `static/site.css` on ui-kit's tokens, with one small script
(`static/site.js`: theme switch, section highlight, contact form). No login.

| Path | What |
| --- | --- |
| `/` | Everything: first screen, about, work, experience, education and certifications, skills, all projects, GitHub, media, writing (once there are posts), contact. Empty sections are left out. |
| `/projects/<slug>` | One project in full. |
| `/blog`, `/blog/<slug>` | Published posts only; 404 until the first is published. |
| `/resume` | Redirects to the uploaded résumé PDF. |
| `/uploads/<name>`, `/static/<name>` | Files, with long cache lifetimes. Pages link static files with `?v=<content hash>`. |
| `/sitemap.xml`, `/robots.txt`, `/favicon.ico` | For search engines and browsers. |

Canonical links, Open Graph and the sitemap use `[site] public_url` (the domain in production).

## Admin API (`/api/site`, admins only)

- `GET`/`PUT /profile`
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
  `uploads-<time>.tar.gz` in `var/backups`, and `site.github_refresh`, hourly.
- [linkedin.py](linkedin.py) - The LinkedIn import. [github.py](github.py) - The GitHub cache and its view.
- [social.py](social.py) - Platforms, icons, embeds, oEmbed. [icons.py](icons.py) - The icons' path data.
- [setup_steps.py](setup_steps.py) - The setup wizard's optional GitHub step: the username goes on the profile.
- [templates/](templates/), [static/](static/) - The public pages' HTML, CSS and script.
