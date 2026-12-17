#!/usr/bin/env bash
# Build the portfolio on this computer and run it on your VPS over SSH. Nothing is built on the server and no
# registry is needed: the image travels over SSH (docker save | docker load). docs/deploy.md explains each step.
#
#   scripts/deploy/deploy.sh setup     # first time: copy files, make .env, load starter content, print the setup code
#   scripts/deploy/deploy.sh deploy    # build, ship and restart (every update after that)
#   scripts/deploy/deploy.sh backup    # take a backup on the server and download it to var/remote-backups/
#   scripts/deploy/deploy.sh logs      # follow the server's logs (Ctrl+C to stop)
#   scripts/deploy/deploy.sh ssh       # a shell in the server's portfolio folder
#
# Settings, from the environment or scripts/deploy/deploy.env (gitignored; start from deploy.env.example):
#   PORTFOLIO_SSH         user@server-address (required)
#   PORTFOLIO_REMOTE_DIR  where the files go on the server (default /srv/portfolio)
#   PORTFOLIO_PLATFORM    the server's CPU (default linux/amd64; linux/arm64 for ARM servers)
#
# On Windows, run it from Git Bash (comes with Git for Windows) with Docker Desktop running.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
[ -f "$HERE/deploy.env" ] && . "$HERE/deploy.env"

SSH_TARGET="${PORTFOLIO_SSH:-}"
REMOTE_DIR="${PORTFOLIO_REMOTE_DIR:-/srv/portfolio}"
PLATFORM="${PORTFOLIO_PLATFORM:-linux/amd64}"
VERSION="$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)"

die() { echo "deploy: $*" >&2; exit 1; }
say() { echo "==> $*"; }
remote() { ssh "$SSH_TARGET" "cd '$REMOTE_DIR' && $*"; }
remote_tty() { ssh -t "$SSH_TARGET" "cd '$REMOTE_DIR' && $*"; }

[ -n "$SSH_TARGET" ] || die "set PORTFOLIO_SSH (user@server), in your shell or scripts/deploy/deploy.env"

build_and_ship() {
  say "Building portfolio-api:$VERSION for $PLATFORM"
  docker build --platform "$PLATFORM" -f "$REPO/infra/Dockerfile" -t "portfolio-api:$VERSION" -t portfolio-api:latest "$REPO"
  say "Sending the image to $SSH_TARGET (a few minutes the first time)"
  docker save "portfolio-api:$VERSION" | gzip | ssh "$SSH_TARGET" "gunzip | docker load"
  ssh "$SSH_TARGET" "docker tag portfolio-api:$VERSION portfolio-api:latest"
}

copy_files() {
  say "Copying compose.yaml and Caddyfile to $REMOTE_DIR"
  ssh "$SSH_TARGET" "mkdir -p '$REMOTE_DIR'"
  scp -q "$REPO/infra/prod/compose.yaml" "$REPO/infra/prod/Caddyfile" "$REPO/infra/prod/env.example" "$SSH_TARGET:$REMOTE_DIR/"
}

case "${1:-}" in
  setup)
    copy_files
    if ! remote "test -f .env"; then
      remote "cp env.example .env && chmod 600 .env"
      say "Made $REMOTE_DIR/.env. Fill it in now (at least PORTFOLIO_DOMAIN), save, and close the editor."
      remote_tty "\${EDITOR:-nano} .env"
    fi
    build_and_ship
    say "Loading the starter content (skipped if the site already has content)"
    remote "docker compose run --rm api python -m portfolio.core.cli site seed" || say "Left the existing content alone"
    say "Starting"
    remote "docker compose up -d --wait"
    domain="$(remote "grep '^PORTFOLIO_DOMAIN=' .env | cut -d= -f2")"
    # Exit 0 with the code while no admin exists; 1 once setup is done. It's in the api's log too.
    if code="$(remote "docker compose exec -T api python -m portfolio.core.cli setup code" 2>/dev/null)"; then
      say "Done. Now open https://$domain/setup and make your admin there (the certificate can take a minute)."
      echo "    The setup wizard asks for this one-time code:"
      echo
      echo "        $code"
      echo
      echo "    Do it now: until an admin exists, the wizard is open to anyone who has the code. It stops working"
      echo "    once you finish. Lost it? scripts/deploy/deploy.sh ssh, then: docker compose logs api"
    else
      say "Done. Open https://$domain (the certificate can take a minute the first time) and https://$domain/admin/"
    fi
    ;;
  deploy)
    copy_files
    build_and_ship
    say "Backing up before the update"
    remote "docker compose exec -T api python -m portfolio.core.cli backup now" || say "No running app to back up (first start?)"
    say "Restarting on the new version (the api migrates the database as it starts)"
    remote "docker compose up -d --remove-orphans"
    remote "docker image prune -f >/dev/null"
    say "Deployed $VERSION"
    ;;
  backup)
    stamp="$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$REPO/var/remote-backups"
    out="$REPO/var/remote-backups/portfolio-$stamp.tar.gz"
    say "Taking a database backup and archiving uploads on the server"
    remote "docker compose exec -T api python -m portfolio.core.cli backup now"
    say "Downloading to $out"
    remote "docker compose exec -T api tar czf - -C /app/var backups uploads" > "$out"
    say "Saved $(du -h "$out" | cut -f1). Keep a copy somewhere besides this computer too."
    ;;
  logs)
    remote_tty "docker compose logs -f --tail 100"
    ;;
  ssh)
    remote_tty "exec \$SHELL -l"
    ;;
  *)
    sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac
