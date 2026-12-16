# apps

Thin entry points. They wire the `portfolio` package up, or serve the admin UI, and contain no business logic: features all
live in [`packages/portfolio`](../packages/portfolio/README.md).

| App | Language | Talks to the app by | Run |
| --- | --- | --- | --- |
| [api](api/README.md) | Python (uv workspace) | importing `portfolio` | `uv run portfolio-api` |
| [worker](worker/README.md) | Python script | importing `portfolio` | `uv run python apps/worker/main.py` |
| [cli](cli/README.md) | Python (uv workspace) | HTTP to the API | `uv run portfolio-cli health` |
| [web](web/README.md) | TypeScript, React, Vite | HTTP to the API | `npm --prefix apps/web run dev` |

`api` and `cli` are members of the uv workspace. `worker` is not a package: its script runs from the repository
root. The Node apps are separate npm packages, each with its own `package.json` and `npm run check`.

## Folder contents

- [api/](api/README.md) - FastAPI on :8099 (`portfolio-api`). Serves the public site (server-rendered), every feature's
  routes, `/livez`, `/health`, and the built admin UI at `/admin/`.
- [worker/](worker/README.md) - `main.py` runs the schedules in `content/schedules.toml` against the features' jobs.
- [cli/](cli/README.md) - `portfolio-cli`, a terminal client of the API over HTTP.
- [web/](web/README.md) - The admin UI: React on `@theyockaman/ui`, one file per page in `src/pages/` (Vite dev
  server on :5180, served by the API at `/admin/` once built).
