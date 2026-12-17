# portfolio-website

Nathan Yockey's portfolio: a fast, server-rendered site for employers and recruiters, with a private admin for
editing everything on it. Built on [AppTemplate](https://github.com/theYockaman/AppTemplate) (FastAPI, SQLite, a
background worker) and [ui-kit](https://github.com/theYockaman/ui-kit) (`@theyockaman/ui`) for the admin.

| Desktop, light | Desktop, dark |
| --- | --- |
| ![Home page on a desktop, light theme](docs/screenshots/desktop-light.png) | ![Home page on a desktop, dark theme](docs/screenshots/desktop-dark.png) |

| Phone, light | Phone, dark | Admin |
| --- | --- | --- |
| ![Home page on a phone, light theme](docs/screenshots/phone-light.png) | ![Home page on a phone, dark theme](docs/screenshots/phone-dark.png) | ![The admin's overview of placeholders left to fill in](docs/screenshots/admin-overview.png) |

| Live GitHub section | LinkedIn import | GitHub settings |
| --- | --- | --- |
| ![The home page's GitHub section: public repositories, recently updated](docs/screenshots/desktop-github.png) | ![The admin's LinkedIn import page](docs/screenshots/admin-import.png) | ![The admin's GitHub page: username and which repositories show](docs/screenshots/admin-github.png) |

## What's on the site

- **First screen:** name, a one-line pitch, roles, availability, **Download résumé** and **Contact me**, all
  visible without scrolling, on a phone too.
- **Work:** featured projects grouped as work case studies, AI and automation, and engineering. Each has
  problem → what I built → result, screenshots and its own page (`/projects/<slug>`). Private repositories say
  "demo on request" instead of a dead link.
- **Experience:** a timeline with measurable wins. **Education and certifications.** **Skills:** grouped.
  **All projects:** a curated list. All of these can be filled from your **LinkedIn** data export
  ([docs/linkedin-import.md](docs/linkedin-import.md)), then edited; importing again keeps your edits.
- **GitHub, live:** your public repositories (pinned, or recently updated, with languages and stars) and, with a
  token, a contribution heatmap. Refreshed hourly; the featured projects above stay hand-picked, and private
  repositories only ever appear as projects you add yourself.
- **Your profiles elsewhere** (LinkedIn, GitHub, X, Instagram, YouTube, Bluesky and more) as icon links marked
  `rel="me"`, and **media**: YouTube and Vimeo videos play in place; other posts show as links.
- **Contact form:** a honeypot field, a per-sender and an hourly limit. Messages go to
  [notifications-kit](https://github.com/theYockaman/notifications-kit) by webhook, with email as the fallback,
  and always land in the admin's **Messages** page.
- **Blog:** built, and hidden (no nav link, no `/blog` page, not in the sitemap) until a post is published.
- Dark and light themes (follows the system, with a switch), keyboard and screen-reader friendly, prints cleanly,
  works without JavaScript. Meta tags, Open Graph, JSON-LD, `sitemap.xml` and `robots.txt`.

## The admin

`/admin/` is for you alone: sign in as the admin you made on the server. It edits the profile (pitch, about,
profiles elsewhere, accent color, photo and résumé PDF), projects, experience, education, certifications, skills,
media and posts, uploads images, imports your LinkedIn export, picks which GitHub repositories show, and shows
contact messages. **Overview** lists every placeholder still on the site, each linking to where you fix it.

In text, a placeholder looks like `{{fill: what to write}}`. The public site shows it highlighted, so nothing
half-written goes unnoticed. The starter content in [content/site/seed.json](content/site/seed.json) uses them
for everything only you know: real numbers for results and wins, dates, titles and company names.

## Run it on your computer

With Python 3.11+, [uv](https://docs.astral.sh/uv/) and Node.js 20+, from the repository root:

```sh
uv run --no-sync python scripts/dev/bootstrap.py --web   # uv sync, npm ci, local config
npm --prefix apps/web run build                           # the admin UI
uv run portfolio site seed                                # starter content
uv run portfolio-api                                      # http://127.0.0.1:8190 and /admin/
# Then open http://127.0.0.1:8190/setup: the setup wizard asks for the one-time code the API printed
# (also: uv run portfolio setup code) and makes the admin. No browser? uv run portfolio users create-admin <you>
```

Or in Docker ([infra/](infra/README.md)): `./install.sh` (`.\install.ps1` on Windows), then
`./compose.sh run --rm api python -m portfolio.core.cli site seed`.

### First run: the setup wizard

A new install has no admin. Open `/setup` (the install and deploy scripts print it): the **setup wizard** asks for
the one-time setup code the server printed to its log and wrote to `var/data/setup-code.txt` (or run
`portfolio setup code` there), then your admin account, the site's name and time zone, and optionally your GitHub
username. Finishing signs you in; the code stops working and the wizard is locked for good. Sign-up stays off: the
portfolio has one admin. No browser? `portfolio users create-admin <you>` still works, and
`portfolio users reset-password <you>` if you're locked out. `portfolio setup reset --keep-data` hands a running
install back to the wizard without touching its content. Details:
[features/setup](packages/portfolio/src/portfolio/features/setup/README.md).

| | |
| --- | --- |
| ![Welcome: the one-time setup code](docs/screenshots/setup-1-welcome.png) | ![The admin account, with strength and match hints](docs/screenshots/setup-2-admin.png) |
| ![Your site: name and time zone](docs/screenshots/setup-3-site.png) | ![The optional GitHub step](docs/screenshots/setup-4-github.png) |

Tests: `uv run python scripts/ci/check.py` runs every check (there is no CI; run it before merging). Browser
tests: `npm --prefix apps/web run e2e`.

## Put it online

[docs/deploy.md](docs/deploy.md) walks through it for a first VPS: buying a server and a domain, DNS, SSH,
the firewall, then `scripts/deploy/deploy.sh setup` and `deploy`. Production runs
[infra/prod/compose.yaml](infra/prod/compose.yaml): Caddy for HTTPS in front of the api and the worker, with
daily backups of the database and uploads.

## Folder contents

- [packages/portfolio](packages/README.md) - The app. The site lives in
  [features/site](packages/portfolio/src/portfolio/features/site/README.md) (content, public pages, uploads) and
  [features/contact](packages/portfolio/src/portfolio/features/contact/README.md) (the form and its delivery).
- [apps/](apps/README.md) - `api` (serves the site and the admin), `worker` (contact delivery, backups), `cli`,
  and `web` (the admin UI, React on `@theyockaman/ui`).
- [content/](content/README.md) - The starter content and its images, and the worker's schedules.
- [configs/](configs/README.md) - Settings profiles. [infra/](infra/README.md) - Docker, local and production.
- [scripts/](scripts/README.md) - Checks, local setup, and [deploy/](scripts/deploy/deploy.sh).
- [docs/](docs/deploy.md) - The deploy guide and the README's screenshots.
- [var/](var/README.md) - Gitignored runtime output: database, uploads, backups, logs.

## MCP tools

AI clients such as Winston, Workbench or Claude Desktop can use the app through
[MCP](https://modelcontextprotocol.io). It is off until you switch it on, and every client signs in with its own token.

| Tool | What it does | Asks first |
| --- | --- | --- |
| `get_site_checklist` | What is still missing or marked "fill" before the site is ready | no |
| `list_site_items`, `get_site_item` | Projects, jobs, education, certifications, skills, media or posts | no |
| `list_contact_messages` | Contact-form messages and whether each was delivered | no |
| `save_post_draft` | Save a blog post as a hidden draft (you publish it in the admin) | yes |
| `mark_message_read`, `retry_message` | Mark a message read or unread, or try delivering it again | yes |

1. Switch it on: put `PORTFOLIO_MCP__ENABLED=true` in `infra/.env`, then run `./compose.sh up -d`.
2. Make a token for one client:
   `./compose.sh exec api python -m portfolio.core.cli mcp create Winston --user <you>`, as an admin: the tools are the admin pages'. It is shown once, acts as that
   user, and only reads. Add `--write` for a client that asks you before it changes anything.
3. Give the client the address `http://127.0.0.1:8190/mcp` and the header `Authorization: Bearer <token>`.

`mcp list` shows the tokens and `mcp revoke <id>` stops one at once. Only their hashes are stored, in
`var/data/mcp-tokens.json`. An MCP token doesn't open the REST API, and an API token doesn't open `/mcp`. Calls are
logged without their contents, and changes are in the audit log. A client that starts programs itself can run
`portfolio mcp stdio` with the token in `PORTFOLIO_MCP_TOKEN`.

To add tools, list them as `TOOLS` in a feature's `tools.py`
([site](packages/portfolio/src/portfolio/features/site/tools.py) is the example). Check a running app with tool-kit's
`toolkit mcp-check http://127.0.0.1:8190/mcp`.

## Versions

[TEMPLATE_VERSION](TEMPLATE_VERSION) records the AppTemplate version this started from;
`python3 scripts/template_diff.py -o template.patch` brings in later template changes.
[CHANGELOG.md](CHANGELOG.md) says what changed here.

## Status

The rebuilt site, ready to deploy once the placeholders are filled in. The admin's **Overview** lists what's left:
a photo, the résumé PDF, contact email, location and LinkedIn; experience dates, titles and company names; real
numbers for results and wins; and screenshots for Winston, ai-kit, Workbench, Hermit and the two case studies.
