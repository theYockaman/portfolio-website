# api

`portfolio-api`: FastAPI on `127.0.0.1:8099`. Wiring only: it starts the app, mounts every feature's router, and serves
the built web UI (`apps/web/dist`) at `/`.

| Path | Who | What |
| --- | --- | --- |
| `/livez` | anyone | The process is up (container health checks). |
| `/health` | signed in | Database check, environment and job kinds. |
| `/api/auth/status`, `/api/auth/login` | anyone | Whether any user exists and setup is needed; sign in. |
| `/api/auth/signup` | anyone, when setup opened sign-up | Make your own staff account. |
| `/api/setup`, `/setup` | anyone, with the setup code, until an admin exists | The first-run setup wizard ([setup](../../packages/portfolio/src/portfolio/features/setup/README.md)). |
| `/api/auth/...` | signed in | Sign out, your account, your API tokens (the `users` feature). |
| `/api/users` | admins | Add, change and deactivate users. |
| `/api/<feature>/...` | as each route declares | Each feature's `routes.py`. |
| `/mcp` | an MCP token | The app's tools for AI clients; 404 until `[mcp] enabled` ([MCP tools](../../README.md#mcp-tools)). |
| `/docs` | anyone | OpenAPI UI. |
| `/` | anyone | The web UI, once built (restart the API after building it). |

"Signed in" means the session cookie from sign-in (the web UI on the same origin), or `Authorization: Bearer` with a
session token (the mobile apps) or a personal API token (`portfolio-cli`, scripts). A request that relies on the cookie
and changes something must send `X-Requested-With: portfolio`. Until an admin exists the API prints a one-time setup code at
startup (to the console and `var/data/setup-code.txt`), which the setup wizard asks for.

```sh
uv run portfolio-api                          # or: uv run python scripts/dev/serve.py api  (auto-reload)
PORTFOLIO_API_PORT=8097 uv run portfolio-api      # a second copy on another port
cd apps/api && uv run pytest
```
