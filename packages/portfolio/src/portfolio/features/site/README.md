# site

The portfolio's content and its public pages. Everything a visitor sees comes from here, and everything is edited
in the admin (`apps/web`) through `/api/site`.

## Content

| Table | What |
| --- | --- |
| `site_profile` | One row: name, pitch, roles, availability, location, email, links, about, accent color, photo, résumé, search description. |
| `site_projects` | Projects: `kind` (`case_study`, `ai`, `engineering`, `other`), `featured`, `visible`, summary, problem, built, result, tech, repo and live links, screenshots. |
| `site_experience` | Jobs: company, role, dates (`YYYY-MM`), summary, wins, tech. |
| `site_skill_groups` | Named groups of skills. |
| `site_posts` | Blog posts. The blog stays hidden until one is published. |
| `site_uploads` | Uploaded files (images and PDFs) in `var/uploads`. |

Text fields take a small, safe Markdown (paragraphs, lists, quotes, `**bold**`, `*italic*`, `` `code` ``, links
to `http(s)`/`mailto` only; HTML is escaped). A placeholder `{{fill: what to write}}` renders highlighted on the site
and shows in `/api/site/placeholders`, the admin's checklist.

## Public pages

Server-rendered with Jinja2 (`templates/`), styled by `static/site.css` on ui-kit's tokens, with one small script
(`static/site.js`: theme switch, section highlight, contact form). No login.

| Path | What |
| --- | --- |
| `/` | Everything: first screen, about, work, experience, skills, all projects, writing (once there are posts), contact. |
| `/projects/<slug>` | One project in full. |
| `/blog`, `/blog/<slug>` | Published posts only; 404 until the first is published. |
| `/resume` | Redirects to the uploaded résumé PDF. |
| `/uploads/<name>`, `/static/<name>` | Files, with long cache lifetimes. |
| `/sitemap.xml`, `/robots.txt`, `/favicon.ico` | For search engines and browsers. |

Canonical links, Open Graph and the sitemap use `[site] public_url` (the domain in production).

## Admin API (`/api/site`, admins only)

- `GET`/`PUT /profile`
- `/projects`, `/experience`, `/skills`, `/posts`: `GET` (list), `POST` (create), `POST /reorder` (ids in order),
  `GET`/`PUT`/`DELETE /<id>`
- `GET /uploads`, `POST /uploads?filename=<name>` (the raw file as the body), `DELETE /uploads/<name>`. Images
  (PNG, JPEG, GIF, WebP) and PDFs only, checked by content, up to `[site] upload_max_mb`.
- `GET /placeholders`: what's still to fill in. `GET /export`: all content as JSON (the seed file's format).

Every change is in the audit log.

## Starter content

`uv run portfolio site seed` loads [content/site/seed.json](../../../../../../content/site/seed.json) and its
images into an empty site (`--replace` clears projects, experience, skills and posts first).
`portfolio site export [file]` writes the current content in the same format.

## Folder contents

- [models.py](models.py), [service.py](service.py) - The tables, and `SiteService` with the validation.
- [routes.py](routes.py) - The admin API. [public.py](public.py) - The public pages.
- [markdown.py](markdown.py) - The Markdown subset. [uploads.py](uploads.py) - Storing and checking files.
- [seed.py](seed.py) - Loading and exporting content. [jobs.py](jobs.py) - `site.archive_uploads`, a daily
  `uploads-<time>.tar.gz` in `var/backups`.
- [templates/](templates/), [static/](static/) - The public pages' HTML, CSS and script.
