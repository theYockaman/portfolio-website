# infra

The Docker image, the Compose stack for running it on your own computer, and [prod/](prod/compose.yaml) for a VPS
(Caddy with automatic HTTPS in front of the api and the worker; [docs/deploy.md](../docs/deploy.md) walks through it).

| File | What |
| --- | --- |
| [Dockerfile](Dockerfile) | Multi-stage build. `web-build` builds the admin (`apps/web/dist`). `api` (the default target) runs `portfolio-api` on :8099: the public site at `/` and the admin at `/admin/`. `web-dev` runs the Vite dev server on :5220. |
| [compose.yaml](compose.yaml) | `api` and `worker` (background jobs: notification delivery, the daily backup) always run. `web` (Vite with hot reload) runs only with `--profile dev`, and `db` (Postgres 17) only with `--profile postgres`. |
| [prod/compose.yaml](prod/compose.yaml), [prod/Caddyfile](prod/Caddyfile), [prod/env.example](prod/env.example) | Production on a VPS: Caddy on :80/:443, the api and the worker, settings in `.env` on the server. `scripts/deploy/deploy.sh` copies them there. |
| [../.dockerignore](../.dockerignore) | Keeps `.venv`, `node_modules`, `var/`, secrets and tests out of the build. |

## Run it

With Docker running, the scripts in the repository root do the usual jobs. Each is safe to run again:

```sh
./install.sh              # build, make the first admin (asks for a name and password), start, wait until it answers
./install.sh --postgres   # the same on Postgres: a random password goes into infra/.env (first install only)
./update.sh               # after getting new files: build, stop, back up ("pre-update"), migrate, start
./compose.sh logs -f api  # any other Compose command, from any folder; adds --profile postgres on Postgres
```

`install.sh` never replaces `infra/.env`, a database or an admin, and backs up an existing database before touching
it. If `update.sh`'s backup or a migration fails, it starts the old version again.

**On Windows**, with Docker Desktop, the PowerShell versions take the same options and do the same steps:
`.\install.ps1` (or `.\install.ps1 --postgres`), `.\update.ps1` and `.\compose.ps1 logs -f api`. They work in the
Windows PowerShell 5.1 that comes with Windows and in PowerShell 7. Windows blocks scripts by default; if it says
running scripts is disabled, run them as `powershell -ExecutionPolicy Bypass -File .\install.ps1`, which allows them
for that one run only. `--postgres` makes `infra\.env` readable by your account alone.

The same steps by hand, from the repository root:

```sh
docker compose -f infra/compose.yaml build
docker compose -f infra/compose.yaml run --rm api python -m portfolio.core.cli site seed   # once: starter content
docker compose -f infra/compose.yaml up -d                  # http://127.0.0.1:8190 (site), /admin/ (admin)
docker compose -f infra/compose.yaml exec api python -m portfolio.core.cli setup code   # the setup wizard's code
docker compose -f infra/compose.yaml --profile dev up -d    # also http://127.0.0.1:5220 (Vite, hot reload)
docker compose -f infra/compose.yaml logs -f api
docker compose -f infra/compose.yaml --profile dev down     # add -v to delete the database volume too
```

Open http://127.0.0.1:8190/setup and make the admin in the setup wizard: it asks for the one-time setup code, which
the API prints to its log (`docker compose -f infra/compose.yaml logs api`) and keeps in `var/data/setup-code.txt`
in the volume until the admin exists. Headless, with no browser? `docker compose -f infra/compose.yaml exec api
python -m portfolio.core.cli users create-admin <you>` makes the admin and locks the wizard. For a terminal or a
script, make a personal token on the **Account** page:
`curl -H "Authorization: Bearer $PORTFOLIO_TOKEN" http://127.0.0.1:8190/health`.
Locked out? `docker compose -f infra/compose.yaml run --rm api python -m portfolio.core.cli users reset-password <you>`.
To hand a running install to its setup wizard again, keeping all its content: back up, then `docker compose -f
infra/compose.yaml exec api python -m portfolio.core.cli setup reset --keep-data` and `docker compose -f
infra/compose.yaml restart api`. Every account is disabled (none deleted); in the wizard, take over the old admin
account or start fresh (details in [the setup feature](../packages/portfolio/src/portfolio/features/setup/README.md)).

`infra/.env`, which Compose reads automatically, is the place for settings such as `PORTFOLIO_DB_PASSWORD`. It is
gitignored and excluded from the image.

## Settings

The image sets `PORTFOLIO_ENV=prod`, `PORTFOLIO_ROOT=/app`, `PORTFOLIO_USE_LOCAL_CONFIG=false` and `PORTFOLIO_API_HOST=0.0.0.0`.
Everything else comes from `configs/` and `PORTFOLIO_*` variables, as outside Docker. Compose passes these through from
your shell or `infra/.env`:

| Variable | Default | What |
| --- | --- | --- |
| `PORTFOLIO_ENV` | `prod` | Config profile (`configs/<env>/portfolio.toml`). |
| `PORTFOLIO_API_PORT` / `PORTFOLIO_WEB_PORT` | `8190` / `5220` | Host ports. |
| `PORTFOLIO_SUBNET` | `10.253.190.0/24` | The stack's network. Fixed so it starts when Docker's default address pools are used up; pick another free /24 if it clashes. |
| `PORTFOLIO_DATABASE_URL` | empty (SQLite) | The database. See "Postgres" below. |
| `PORTFOLIO_DB_PASSWORD` | none | The Postgres password, with `--profile postgres`. |

The database (with SQLite) and logs live in the `portfolio-var` volume, mounted at `/app/var`.

## Postgres

SQLite is the default. To run on Postgres instead, add to `infra/.env` (gitignored):

```sh
PORTFOLIO_DB_PASSWORD=<openssl rand -hex 32>
PORTFOLIO_DATABASE_URL=postgresql+psycopg://portfolio:<the same password>@db:5432/portfolio
```

Then start with the profile, every time:

```sh
docker compose -f infra/compose.yaml --profile postgres up --build -d
docker compose -f infra/compose.yaml exec db psql -U portfolio             # a SQL shell
docker compose -f infra/compose.yaml --profile postgres down           # add -v to delete both volumes
```

The API migrates the database on start, as with SQLite. Postgres keeps its data in the `portfolio-db` volume and has no
published port: the API reaches it as `db:5432` inside Compose, so it never collides with another Postgres on the
machine. Moving existing data from SQLite to Postgres is not automated; export and import it, or start fresh.

Outside Docker, set `database_url` in `configs/local/portfolio.toml` (or `PORTFOLIO_DATABASE_URL`) to any Postgres server.

## Backups

Backups go to `var/backups/` in the `portfolio-var` volume (an exact copy on SQLite, a portable `.jsonl.gz` on
Postgres; see [backups](../packages/portfolio/src/portfolio/features/backups/README.md)). The `worker` service takes one
daily. To take one now, or list them, use the API container:

```sh
docker compose -f infra/compose.yaml exec api python -m portfolio.core.cli backup now
docker compose -f infra/compose.yaml exec api python -m portfolio.core.cli backup list
docker compose -f infra/compose.yaml cp api:/app/var/backups ./backups      # copy them off the machine's volume
```

Restore needs the API and the worker stopped, so run it in a one-off container on the same volume (add
`--profile postgres` to each command on Postgres):

```sh
docker compose -f infra/compose.yaml stop worker api
docker compose -f infra/compose.yaml run --rm --no-deps api python -m portfolio.core.cli backup restore <file>
docker compose -f infra/compose.yaml start api worker
```

## Notifications

Email and push go out from the `worker` service (in-app notifications need nothing). Set the channels with these
variables in your shell or `infra/.env`; unset means off. See
[notifications](../packages/portfolio/src/portfolio/features/notifications/README.md).

| Variable | What |
| --- | --- |
| `PORTFOLIO_NOTIFICATIONS__PUBLIC_URL` | The app's address, for links in email and push. |
| `PORTFOLIO_NOTIFICATIONS__EMAIL__HOST`, `__PORT` (587), `__USERNAME`, `__PASSWORD`, `__FROM_ADDRESS` | The SMTP server. |
| `PORTFOLIO_NOTIFICATIONS__PUSH__SERVER`, `__TOKEN` | The ntfy server, and an access token if it needs one. |

## Security

- Until an admin exists, the only thing anyone can do is the setup wizard, and it needs the one-time setup code
  that only the server's log and data folder hold. Its endpoints are rate-limited, it's locked for good once setup
  finishes (enforced by the API, in one transaction, so two people can't both claim it), and the code is never in
  an HTTP response. Every route but `/livez`, `/api/auth/status`, sign-in, the setup wizard and the web UI needs a
  signed-in user.
- A browser write needs `X-Requested-With: portfolio` and must come from the app's own address: its `Origin` must
  match the `Host` it was sent to (so `http://127.0.0.1:8099`, `http://my-pc:8099` over Tailscale or a LAN
  address all work, over plain http too), or be in `cors_origins` or `notifications.public_url`. The session
  cookie is `HttpOnly`, `SameSite=Lax`, and `Secure` whenever the request came over https.
- `PORTFOLIO_ALLOWED_HOSTS='["my-pc","*.ts.net","100.101.102.103"]'` limits the host names the API answers to
  (localhost always works); other names get 400. Empty, the default, allows any, because a container can't see
  the names it's reached by.
- Host ports bind to `127.0.0.1` only. To reach the stack from your own devices, use
  [Tailscale](#run-it-on-a-mac-for-your-tailnet) rather than changing `ports`. To open it to a wider network,
  change the host side of `ports` in `compose.yaml` and put TLS in front of it.
- The API runs as an unprivileged user (`portfolio`, uid 10001). `var/` is its only writable folder.
- `configs/local/portfolio.toml` and `.env` files never enter the image.

## Run it on a Mac for your tailnet

To use the app from your own devices (phone, laptop) without opening it to the internet: run the stack on a Mac
that stays on, and let [Tailscale](https://tailscale.com) give it an HTTPS address that only your tailnet can reach.
The ports stay on `127.0.0.1`; Tailscale forwards to them on the Mac itself.

1. **Install** Docker Desktop and the Tailscale app, and sign in to Tailscale. In the tailnet's admin console, turn
   on MagicDNS and HTTPS certificates (DNS page).
2. **Start the stack** with `./install.sh` from the repository root (see [Run it](#run-it)). It waits until the
   app answers on `http://127.0.0.1:8190`, then prints the setup wizard's address and one-time code. Install new versions later with `./update.sh`.

3. **Serve it on the tailnet.** The Mac app's CLI is inside the app bundle:

   ```sh
   alias tailscale=/Applications/Tailscale.app/Contents/MacOS/Tailscale
   tailscale serve --bg http://127.0.0.1:8190      # https://<mac-name>.<tailnet>.ts.net -> the API and web UI
   tailscale serve status                          # shows the address and "(tailnet only)"
   ```

   Open `https://<mac-name>.<tailnet>.ts.net` on another device in the tailnet and sign in as that admin.
   The first request can take a few seconds while Tailscale gets the certificate. Never run `tailscale funnel`:
   that publishes to the internet.
4. **Start on boot.** In Docker Desktop's settings, turn on "Start Docker Desktop when you sign in"; the `api`
   service has `restart: unless-stopped`, so it comes back with Docker. Tailscale starts at login too (its menu
   has "Launch at login"), and `--bg` keeps the serve setting across restarts. Both are apps, so the Mac must be
   signed in: turn on automatic login, and in System Settings > Battery (or Energy) stop the Mac sleeping when
   the display is off.
5. **Stop or remove it:** `tailscale serve --https=443 off`, then `docker compose -f infra/compose.yaml down`.

Who can reach it: every device your tailnet's access rules allow, and devices you share this Mac with. They still
have to sign in: only `/livez`, sign-in and the web UI's files are open.

### Backups

The database lives in the `portfolio-var` volume, inside Docker Desktop's virtual disk, which Time Machine doesn't
back up usefully. Copy it out while the app runs (SQLite's backup API takes a consistent copy):

```sh
docker compose -f infra/compose.yaml exec api python -c \
  "import sqlite3; sqlite3.connect('var/data/portfolio.db').backup(sqlite3.connect('/tmp/portfolio.db'))"
docker compose -f infra/compose.yaml cp api:/tmp/portfolio.db ~/Backups/portfolio-$(date +%F).db
```

Then let Time Machine or another backup tool keep that folder. To restore, copy a backup in and write it over the
database the same way, so the file keeps the app user's ownership:

```sh
docker compose -f infra/compose.yaml cp ~/Backups/portfolio-2026-01-31.db api:/tmp/restore.db
docker compose -f infra/compose.yaml exec api python -c \
  "import sqlite3; sqlite3.connect('/tmp/restore.db').backup(sqlite3.connect('var/data/portfolio.db'))"
```

## When you change the app

- **Add or remove a uv workspace member:** update the `COPY .../pyproject.toml` lines in the Dockerfile to match the
  root `pyproject.toml`. uv needs every member's `pyproject.toml` to read the lock file.
- **Drop the web UI:** delete the `web-*` stages, the `COPY --from=web-build` line and the `web` service.
- **Add a setting the worker or API reads from the environment:** add it to `x-app-environment` in `compose.yaml`,
  so both services get it.
