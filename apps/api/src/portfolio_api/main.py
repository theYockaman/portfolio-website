"""FastAPI app on :8099. Wiring only: startup, feature routers, health, CORS, the admin UI.

No business logic: that lives in ``portfolio.features``.

Run::

    portfolio-api                         # or: uvicorn portfolio_api.main:app --port 8099
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import Response
from portfolio.core.config import AppConfig, get_config
from portfolio.core.db import ping
from portfolio.core.lifecycle import shutdown, startup
from portfolio.core.mcp import PATH as MCP_PATH
from portfolio.core.mcp import make_mcp
from portfolio.core.web import current_app
from portfolio.features.setup.service import prepare as prepare_setup
from portfolio.features.users.auth import CSRF_HEADER, CURRENT_USER


def create_app(cfg: AppConfig | None = None) -> FastAPI:
    """Build the FastAPI app for ``cfg`` (the process config by default)."""
    cfg = cfg or get_config()
    mcp = make_mcp(cfg, lambda: app.state.app)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Start the app on boot and close it on shutdown."""
        app.state.app = await startup(cfg)
        with app.state.app.session() as session:
            prepare_setup(session, app.state.app.cfg)  # no admin yet: print the one-time setup code
        try:
            async with mcp.lifespan():
                yield
        finally:
            await shutdown(app.state.app)

    app = FastAPI(title=cfg.app_name, version="0.1.0", lifespan=lifespan)
    install_cors(app, cfg)
    install_host_check(app, cfg)

    from portfolio.features import routers

    for router in routers():
        app.include_router(router)

    # The app's tools for AI clients. It signs callers in itself, and answers 404 until [mcp] enabled is on.
    app.add_route(MCP_PATH, mcp, methods=["GET", "POST", "DELETE"], include_in_schema=False)

    @app.get("/livez")
    async def livez() -> dict:
        """Say the process is up; no sign-in, no detail."""
        return {"ok": True}

    @app.get("/health", dependencies=[CURRENT_USER])
    async def health(request: Request) -> dict:
        """Report the database, the environment and the registered job kinds."""
        running = current_app(request)
        try:
            ping(running.engine)
            database = "ok"
        except Exception as exc:  # noqa: BLE001 - report any database failure
            database = f"error: {exc}"
        return {"ok": database == "ok", "env": running.cfg.env, "database": database,
                "jobs": running.jobs.kinds()}

    mount_web(app, cfg.paths.web_dist)
    return app


LOCAL_HOSTS = ["localhost", "127.0.0.1", "::1", "[::1]"]


def install_host_check(app: FastAPI, cfg: AppConfig) -> bool:
    """Answer only to ``allowed_hosts`` (plus localhost) when any are set, against DNS rebinding; returns whether it
    did. Off by default: inside a container the app can't tell which names (a tailnet name, a LAN address) reach it."""
    if not cfg.allowed_hosts:
        return False
    from starlette.middleware.trustedhost import TrustedHostMiddleware

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[*cfg.allowed_hosts, *LOCAL_HOSTS])
    return True


def install_cors(app: FastAPI, cfg: AppConfig) -> bool:
    """Allow browsers on ``cors_origins`` to call the API; returns whether any are set.

    Not needed when the API serves the web UI or Vite proxies to it (one origin). Cross-origin callers (the mobile
    apps) sign in with a bearer token, so cookies are never allowed across origins.
    """
    if not cfg.cors_origins:
        return False
    from fastapi.middleware.cors import CORSMiddleware

    app.add_middleware(CORSMiddleware, allow_origins=cfg.cors_origins,
                       allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
                       allow_headers=["Authorization", "Content-Type", CSRF_HEADER])
    return True


def mount_web(app: FastAPI, dist: Path) -> bool:
    """Serve the built admin UI at ``/admin/`` when it exists. Returns whether it mounted.

    The public pages are server-rendered by the site feature at ``/``; only the admin is a single-page app.
    """
    from fastapi.responses import RedirectResponse
    from fastapi.staticfiles import StaticFiles

    if not (dist / "index.html").is_file():
        return False

    @app.get("/admin", include_in_schema=False)
    async def admin_root() -> RedirectResponse:
        """The admin lives at /admin/."""
        return RedirectResponse("/admin/", status_code=308)

    class AdminFiles(StaticFiles):
        """The build, with cache rules: hashed ``assets/`` files forever, everything else checked on each visit.

        So after a deploy the next page load picks up the new build instead of an old ``index.html``.
        """

        def file_response(self, full_path: str | os.PathLike[str], *args: Any, **kwargs: Any) -> Response:
            """Add Cache-Control to every file."""
            response = super().file_response(full_path, *args, **kwargs)
            hashed = Path(full_path).parent.name == "assets"
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
            return response

    app.mount("/admin", AdminFiles(directory=dist, html=True), name="admin")
    return True


app = create_app()


def main() -> None:
    """Run the API with uvicorn on the configured host and port."""
    import uvicorn

    cfg = get_config()
    uvicorn.run("portfolio_api.main:app", host=cfg.api_host, port=cfg.api_port)


if __name__ == "__main__":
    main()
