# web

`@portfolio/web`: the portfolio's admin, for the site owner only. React 19 on
[`@theyockaman/ui`](https://github.com/theYockaman/ui-kit), built by Vite on Node.js 20+. `portfolio-api` serves the
built `dist/` at `/admin/` (restart the API after building). The public pages are not here: the API renders them
(`packages/portfolio/src/portfolio/features/site`).

```sh
cd apps/web
npm ci
npm run dev          # http://127.0.0.1:5180/admin/, with `uv run portfolio-api` running in another terminal
npm run check        # tsc --noEmit, then vitest
npm run build        # type-check, then write dist/
npm run e2e:install  # once per machine: the Chromium build Playwright drives
npm run e2e          # build, then Playwright against the real API (see below)
```

In development Vite proxies `/api`, `/uploads` and `/livez` to the API (`PORTFOLIO_API_URL`, default
`http://127.0.0.1:8099`), so there is one origin and the session cookie works.

## Pages

Hash routes in [src/main.tsx](src/main.tsx), one file each in [src/pages/](src/pages/):

| Route | Page |
| --- | --- |
| `#/` | Overview: placeholders still on the site, each linking to its editor, and whether contact delivery is set up. |
| `#/profile` | Name, headline, roles, location, email; open to work (roles, remote/hybrid/on-site, availability, scheduling link); what you're focused on now and interests outside work; your story; résumé PDF and photo; accent color and search description. |
| `#/projects`, `#/experience`, `#/education`, `#/certifications`, `#/skills`, `#/media`, `#/posts` | Lists with reordering, and an editor for each item. |
| `#/import` | Import a LinkedIn data export: choose the zip, check the preview, import. |
| `#/github` | The GitHub username, which public repositories show, and Refresh now. |
| `#/social` | Your profiles elsewhere (shown as icons), which of them show their latest posts, each feed's last read, and Read feeds now. |
| `#/files` | Uploaded images and PDFs. |
| `#/messages` | Contact messages: read, retry delivery, delete. |
| `#/account` | Change your password. |
| `#/setup` | The first-run setup wizard ([src/pages/Setup.tsx](src/pages/Setup.tsx)): shown instead of sign-in while no admin exists; `/setup` redirects here. Setup code, admin account, site name and time zone, then a step for each `setup_steps.py` a feature has (the site's GitHub username), drawn from its fields. After `portfolio setup reset --keep-data` it also offers to take over the old admin account. |

[src/api.ts](src/api.ts) is the only code that talks to the API; it sends `X-Requested-With: portfolio`, which the
API requires before a cookie may change anything, and signs out on a 401.

## End-to-end tests

`npm run e2e` builds `dist/`, copies `configs/`, `content/` and `dist/` into a fresh root under `var/e2e/`, makes an
admin there, loads the starter content (`portfolio site seed`) and starts `portfolio-api` on :8182
(`E2E_API_PORT` to change it). Chromium then drives the public site and the admin through the real API. Each run
starts fresh and never touches `var/data/`. The `setup` project gets a second API of its own on :8184
(`E2E_SETUP_PORT`, root `var/e2e-setup/`) with no admin, and walks the setup wizard with the code that server wrote;
`E2E_SCREENSHOTS=<folder>` saves a picture of each step (`docs/screenshots/setup-*.png`).

```sh
npx playwright test e2e/admin.spec.ts --headed    # one file, with a visible browser
npx playwright test --ui                          # pick and watch tests interactively
E2E_BASE_URL=http://127.0.0.1:8180 E2E_USERNAME=<admin> E2E_PASSWORD=... npx playwright test   # a running stack
```

Import `test` and `expect` from [e2e/fixtures.ts](e2e/fixtures.ts): it signs each page in as the run's admin
(`test.use({ as: null })` starts signed out, like a visitor). Vitest in `tests/` covers the helpers.
