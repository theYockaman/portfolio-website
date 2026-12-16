#!/bin/sh
# Install Portfolio in Docker on this computer. Safe to run again. From any folder:
#   ./install.sh              the database is SQLite, in the portfolio-var volume
#   ./install.sh --postgres   Postgres instead (first install only): puts a random password in infra/.env
# It builds the image, starts the API, web UI and worker, and waits until they answer. On a new install it ends by
# printing the address and the one-time setup code: you make the first admin in the browser, in the setup wizard.
# It never replaces infra/.env, a database or an admin, and it asks nothing.
# Run on an app that's already installed, it backs the database up first. For a new version, use ./update.sh.
# Headless (no browser)? After it finishes: ./compose.sh exec api python -m portfolio.core.cli users create-admin <you>
set -e
cd "$(dirname "$0")"
cli() { ./compose.sh run --rm -T api python -m portfolio.core.cli "$@"; }
# The last NAME= line of infra/.env, without quotes or Windows line endings; empty if there is none.
env_value() { [ -f infra/.env ] && sed -n "s/^$1=//p" infra/.env | tail -n 1 | tr -d "\r\"'" || true; }

postgres=0
case "${1:-}" in
  "") ;;
  --postgres) postgres=1 ;;
  *) echo "Unknown option: $1 (the only option is --postgres)" >&2; exit 1 ;;
esac

command -v docker >/dev/null 2>&1 || { echo "Docker isn't installed. Install Docker Desktop, open it, then run this again." >&2; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "This needs Docker Compose v2. Update Docker Desktop." >&2; exit 1; }
docker info >/dev/null 2>&1 || { echo "Docker isn't running. Open Docker Desktop, wait for it to start, then run this again." >&2; exit 1; }

# As in Compose, a value set in the shell wins over infra/.env.
url="${PORTFOLIO_DATABASE_URL-$(env_value PORTFOLIO_DATABASE_URL)}"
case "$url" in
  postgresql*)
    if [ -z "${PORTFOLIO_DB_PASSWORD-$(env_value PORTFOLIO_DB_PASSWORD)}" ]; then
      echo "PORTFOLIO_DATABASE_URL is a Postgres address, but PORTFOLIO_DB_PASSWORD isn't set. See infra/README.md, \"Postgres\"." >&2
      exit 1
    fi ;;
esac

echo "Building..."
./compose.sh build

# "database at None" means no tables yet: a new install, or one that stopped before making the database.
state="$(cli db current)"
case "$state" in *"database at None"*) fresh=1 ;; *) fresh=0 ;; esac

if [ "$postgres" = 1 ]; then
  case "$url" in
    postgresql*) echo "Postgres is already set up." ;;
    ?*) echo "PORTFOLIO_DATABASE_URL is already set to something else. See infra/README.md, \"Postgres\"." >&2; exit 1 ;;
    *)
      if [ "$fresh" = 0 ]; then
        echo "This computer already has a Portfolio database on SQLite. Moving to Postgres would leave its data behind;" >&2
        echo "see infra/README.md, \"Postgres\"." >&2
        exit 1
      fi
      password="$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')"
      (
        umask 077
        if [ -s infra/.env ] && [ -n "$(tail -c1 infra/.env)" ]; then echo >> infra/.env; fi
        echo "PORTFOLIO_DB_PASSWORD=$password" >> infra/.env
        echo "PORTFOLIO_DATABASE_URL=postgresql+psycopg://portfolio:$password@db:5432/portfolio" >> infra/.env
      )
      chmod 600 infra/.env  # umask covers only a new file; an existing one may be readable by others
      echo "Wrote a random Postgres password to infra/.env (only you can read the file)."
      url=postgresql ;;
  esac
fi

if [ "$fresh" = 0 ]; then
  echo "There is a database already, so backing it up first..."
  cli backup now --label pre-install
fi

echo "Starting the API, the web UI and the worker (this can take half a minute)..."
if ! ./compose.sh up -d --wait; then
  echo "It didn't start. If the message above says a port is already in use, another copy is running there," >&2
  echo "or set PORTFOLIO_API_PORT in infra/.env. Otherwise see what went wrong with: ./compose.sh logs --tail 50 api" >&2
  exit 1
fi

port="${PORTFOLIO_API_PORT:-$(env_value PORTFOLIO_API_PORT)}"
port="${port:-8190}"
echo
# Exit 0 with the code while setup is needed; 1 once an admin exists. The code is in the API's log too.
if code="$(./compose.sh exec -T api python -m portfolio.core.cli setup code 2>/dev/null)"; then
  echo "Done. To finish, open http://127.0.0.1:$port/setup and make the first admin there."
  echo "The setup wizard asks for this one-time code:"
  echo
  echo "    $code"
  echo
  echo "(It's also in the API's log: ./compose.sh logs api. It stops working once the admin exists.)"
else
  echo "Done. Open http://127.0.0.1:$port/admin/ and sign in as the admin."
fi
echo "It answers on this computer only. To use it from your other devices, see infra/README.md,"
echo "\"Run it on a Mac for your tailnet\" (tailscale serve --bg http://127.0.0.1:$port)."
if [ -z "${PORTFOLIO_NOTIFICATIONS__EMAIL__HOST-$(env_value PORTFOLIO_NOTIFICATIONS__EMAIL__HOST)}" ]; then
  echo "Email notifications are off until you set them up: infra/README.md, \"Notifications\"."
fi
echo "To install a newer version later, get the new files and run ./update.sh."
