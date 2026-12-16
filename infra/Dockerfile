# Portfolio container image. Build from the repository root:
#
#   docker build -f infra/Dockerfile -t portfolio-api .                    # the API: public site + admin UI
#   docker build -f infra/Dockerfile --target web-dev -t portfolio-web .   # the Vite dev server
#
# Stages: web-deps -> web-dev (Vite on :5220) -> web-build (apps/web/dist) -> api (FastAPI on :8099).
# The last stage is the default target.

# ---- Web UI -------------------------------------------------------------------------------------
FROM node:24-slim AS web-deps
WORKDIR /web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

# Hot-reload dev server. Compose bind-mounts apps/web over /web; PORTFOLIO_API_URL points the proxy at the API.
FROM web-deps AS web-dev
COPY apps/web ./
EXPOSE 5220
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

FROM web-dev AS web-build
RUN npm run build

# ---- API ----------------------------------------------------------------------------------------
FROM python:3.12-slim AS api
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1
WORKDIR /app

# Third-party dependencies first, so source edits don't reinstall them. uv needs every workspace
# member's pyproject.toml to read the lock; keep this list in step with the root pyproject.toml.
COPY pyproject.toml uv.lock ./
COPY packages/utilities-kit/pyproject.toml packages/utilities-kit/
COPY packages/portfolio/pyproject.toml packages/portfolio/
COPY apps/api/pyproject.toml apps/api/
COPY apps/cli/pyproject.toml apps/cli/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-workspace --package portfolio-api

# Then the app itself: the packages, the API, settings and content (configs/local is excluded by .dockerignore).
COPY packages packages
COPY apps/api apps/api
COPY apps/worker/main.py apps/worker/main.py
COPY configs configs
COPY content content
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --package portfolio-api
COPY --from=web-build /web/dist apps/web/dist

# Run as an unprivileged user; var/ (database, logs) is the only writable folder and is a volume.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin portfolio \
    && mkdir -p var/data var/logs var/uploads var/backups && chown -R portfolio var
USER portfolio

# Listening beyond loopback needs an admin user: the API refuses to start until `portfolio users create-admin` has run.
ENV PORTFOLIO_ROOT=/app \
    PORTFOLIO_ENV=prod \
    PORTFOLIO_USE_LOCAL_CONFIG=false \
    PORTFOLIO_API_HOST=0.0.0.0 \
    PORTFOLIO_API_PORT=8099
VOLUME ["/app/var"]
EXPOSE 8099
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8099/livez', timeout=2)"]
CMD ["portfolio-api"]
