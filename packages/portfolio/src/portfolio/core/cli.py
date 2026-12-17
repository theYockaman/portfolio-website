"""The ``portfolio`` command: check the setup, show the settings, migrate and back up the database, manage users, and
print the setup wizard's one-time code."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import sys
import tomllib
from pathlib import Path

from portfolio.core import db as database
from portfolio.core.config import AppConfig, load_config
from portfolio.features import feature_modules, feature_names


def validate() -> int:
    """Load the config, the content files and every feature; print problems and return 1 on any."""
    problems: list[str] = []
    try:
        cfg = load_config()
    except Exception as exc:  # noqa: BLE001 - report every kind of config failure the same way
        print(f"config: {exc}")
        return 1
    if cfg.paths.schedules.is_file():
        try:
            tomllib.loads(cfg.paths.schedules.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            problems.append(f"{cfg.paths.schedules}: {exc}")
    tables = 0
    try:
        tables = database.load_models()
        for kind in ("routes", "jobs", "tools"):
            feature_modules(kind)  # import errors in any feature surface here
    except Exception as exc:  # noqa: BLE001
        problems.append(f"features: {exc}")
    for problem in problems:
        print(problem)
    print(f"env={cfg.env} features={len(feature_names())} tables={tables} "
          f"migrations_head={database.head()} problems={len(problems)}")
    return int(bool(problems))


def db_command(cfg: AppConfig, args: argparse.Namespace) -> int:
    """``portfolio db upgrade``, ``current`` or ``revision -m MESSAGE [--empty]``."""
    cfg.paths.ensure()
    engine = database.make_engine(cfg.db_url)
    try:
        if args.action == "upgrade":
            database.upgrade(engine)
            print(f"database at {database.current(engine)}")
        elif args.action == "current":
            print(f"database at {database.current(engine)}, latest is {database.head()}")
        else:
            if database.current(engine) != database.head():
                print("upgrade the database first: portfolio db upgrade")
                return 1
            path = database.revision(engine, args.message, empty=args.empty)
            print(f"wrote {path}\nreview it, then run: portfolio db upgrade")
    finally:
        engine.dispose()
    return 0


def backup_command(cfg: AppConfig, args: argparse.Namespace) -> int:
    """``portfolio backup now``, ``list``, ``prune`` or ``restore FILE``."""
    from portfolio.features.backups import service as backups

    folder = cfg.paths.ensure().backups
    if args.action == "list":
        found = backups.list_backups(folder)
        for backup in found:
            print(f"{backup.path.name}  {backup.size:>12,} bytes")
        print(f"{len(found)} backup(s) in {folder}")
        return 0
    if args.action == "prune":
        removed = backups.prune(folder, cfg.backups.keep_daily, cfg.backups.keep_weekly)
        print(f"deleted {len(removed)}: {', '.join(p.name for p in removed) or 'nothing'}")
        return 0
    engine = database.make_engine(cfg.db_url)
    try:
        if args.action == "now":
            backup = backups.snapshot(engine, folder, portable=args.portable, label=args.label)
            print(f"wrote {backup.path} ({backup.size:,} bytes)")
            return 0
        path = Path(args.file)
        backup = backups.Backup.parse(path if path.is_file() else folder / path.name)
        if backup is None:
            print(f"no backup named {args.file} (see: portfolio backup list)")
            return 1
        if backups.api_running(cfg) and not args.force:
            print(f"the API answers on port {cfg.api_port}: stop it first, or pass --force")
            return 1
        safety = backups.snapshot(engine, folder, label="pre-restore")
        revision = backups.restore(engine, backup)
        print(f"restored {backup.path.name}; database at {revision}. The previous database is in {safety.path.name}")
    finally:
        engine.dispose()
    return 0


def site_command(cfg: AppConfig, args: argparse.Namespace) -> int:
    """``portfolio site seed [--replace]`` or ``site export [FILE]``."""
    from portfolio.core.lifecycle import App
    from portfolio.features.site import seed

    paths = cfg.paths.ensure()
    engine = database.make_engine(cfg.db_url)
    database.upgrade(engine)
    app = App(cfg=cfg, engine=engine)
    try:
        with app.session() as session:
            if args.action == "export":
                text = json.dumps(seed.export(session), indent=2, ensure_ascii=False)
                if args.file:
                    Path(args.file).write_text(text + chr(10), encoding="utf-8")
                    print(f"wrote {args.file}")
                else:
                    print(text)
                return 0
            try:
                counts = seed.load(session, seed.seed_folder(paths.content), paths.uploads, replace=args.replace,
                                   max_bytes=cfg.site.upload_max_mb * 1024 * 1024)
            except ValueError as exc:
                print(exc)
                return 1
        print("seeded: " + ", ".join(f"{count} {name}" for name, count in counts.items()))
        return 0
    finally:
        engine.dispose()


def read_password(from_stdin: bool) -> str:
    """A new password: one line from stdin (for scripts), or typed twice without echo."""
    if from_stdin:
        return sys.stdin.readline().rstrip("\n")
    first = getpass.getpass("New password: ")
    if first != getpass.getpass("Again: "):
        raise ValueError("the passwords differ")
    return first


def users_command(cfg: AppConfig, args: argparse.Namespace) -> int:
    """``portfolio users list``, ``create-admin``, ``create``, ``reset-password`` (or ``set-password``) or
    ``deactivate``: run on the server, for a headless install and for an admin locked out of the web UI."""
    from portfolio.core.actor import Actor
    from portfolio.core.lifecycle import shutdown, startup
    from portfolio.features.setup.service import SetupService
    from portfolio.features.users.service import UsersService

    app = asyncio.run(startup(cfg))
    try:
        with app.session() as session:
            users = UsersService(session, cfg.auth, Actor.system("cli"))  # audited as "system via cli"
            if args.action == "list":
                for user in users.list():
                    state = "" if user.active else "  (deactivated)"
                    print(f"{user.id:>4}  {user.username:<32} {user.role}{state}")
                return 0
            if args.action in {"create-admin", "create"}:
                role = "admin" if args.action == "create-admin" else args.role
                user = users.create(args.username, read_password(args.password_stdin), role)
                if role == "admin":
                    SetupService(session, cfg).finish("cli", user.username)  # the wizard is locked from now on
                print(f"created {user.role} {user.username}")
                return 0
            target = users.by_username(args.username)
            if target is None:
                print(f"no user named {args.username} (see: portfolio users list)")
                return 1
            if args.action in {"reset-password", "set-password"}:
                users.set_password(target.id, read_password(args.password_stdin))
                print(f"set the password of {target.username}; their sessions are signed out and any lockout lifted")
            else:
                users.update(target.id, active=False)
                print(f"deactivated {target.username} and signed them out")
            return 0
    except ValueError as exc:
        print(f"refused: {exc}")
        return 1
    finally:
        asyncio.run(shutdown(app))


def setup_command(cfg: AppConfig, args: argparse.Namespace) -> int:
    """``portfolio setup status``, ``code`` or ``reset --keep-data``: whether the setup wizard is open, its one-time
    code, and opening it again on an install with data."""
    from portfolio.core.actor import Actor
    from portfolio.core.lifecycle import shutdown, startup
    from portfolio.features.setup import code
    from portfolio.features.setup.service import SetupService

    app = asyncio.run(startup(cfg))
    try:
        if args.action == "reset":
            with app.session() as session:
                result = SetupService(session, cfg).reset(Actor.system("cli"))
            print(f"setup reset: disabled {len(result.disabled)} account(s) "
                  f"({', '.join(result.disabled) or 'none'}), revoked {result.tokens_revoked} API token(s); "
                  "all content kept")
            print(f"open /setup and enter this code: {code.pretty(result.code)}")
            print("restart the API so its log shows the code too; the new admin can take over an old account")
            return 0
        with app.session() as session:
            needed = SetupService(session, cfg).needed()
        if not needed:
            code.clear(cfg)
            print("setup is done: sign in, or use `users reset-password` if you are locked out")
            return 0 if args.action == "status" else 1
        if args.action == "status":
            print("setup is needed: open /setup in the browser and enter the code from `setup code`")
            return 0
        print(code.pretty(code.ensure(cfg)))
        return 0
    finally:
        asyncio.run(shutdown(app))


def mcp_command(cfg: AppConfig, rest: list[str]) -> int:
    """``portfolio mcp create NAME --user U [--write]``, ``list`` and ``revoke ID`` (the tokens AI clients sign in with), or
    ``stdio``: serve one client that starts this command, signed in with ``PORTFOLIO_MCP_TOKEN``."""
    from tool_kit.mcp.server.tokens import tokens_command

    from portfolio.core.lifecycle import shutdown, startup
    from portfolio.core.mcp import make_mcp, token_store
    from portfolio.features.users.service import UsersService

    app = asyncio.run(startup(cfg))

    def user_id(username: str) -> int | None:
        """The id of the active user with this name."""
        with app.session() as session:
            user = UsersService(session).by_username(username)
        return user.id if user and user.active else None

    try:
        if rest == ["stdio"]:
            make_mcp(cfg, lambda: app).serve_stdio(os.environ.get("PORTFOLIO_MCP_TOKEN"))
            return 0
        code = tokens_command(token_store(cfg, lambda: app), rest, prog="portfolio mcp", user_id=user_id)
        if code == 0 and rest[0] == "create" and not cfg.mcp.enabled:
            print("MCP is off: set PORTFOLIO_MCP__ENABLED=true and restart the API to switch it on.")
        return code
    finally:
        asyncio.run(shutdown(app))


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and run a subcommand."""
    parser = argparse.ArgumentParser(prog="portfolio", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate", help="Check config, content and features")
    commands.add_parser("config", help="Print the effective settings (secrets masked)")
    commands.add_parser("paths", help="Print the folders the app uses")
    db = commands.add_parser("db", help="Migrate the database").add_subparsers(dest="action", required=True)
    db.add_parser("upgrade", help="Apply every migration (startup does this too)")
    db.add_parser("current", help="Show the database's revision and the latest one")
    new = db.add_parser("revision", help="Write the next migration from the models")
    new.add_argument("-m", "--message", required=True, help="what the migration does")
    new.add_argument("--empty", action="store_true", help="write an empty migration, for data changes")
    backup = commands.add_parser("backup", help="Back up and restore the database")
    actions = backup.add_subparsers(dest="action", required=True)
    now = actions.add_parser("now", help="Take a snapshot into var/backups")
    now.add_argument("--portable", action="store_true", help="a .jsonl.gz that restores onto SQLite or Postgres")
    now.add_argument("--label", help="added to the file name, e.g. before-import")
    actions.add_parser("list", help="The backups, newest first")
    actions.add_parser("prune", help="Delete the backups the retention rule doesn't keep")
    restore = actions.add_parser("restore", help="Replace the database with a backup (stop the API first)")
    restore.add_argument("file", help="a file in var/backups, or a path")
    restore.add_argument("--force", action="store_true", help="restore even though the API answers")
    site = commands.add_parser("site", help="The portfolio's content").add_subparsers(dest="action", required=True)
    load = site.add_parser("seed", help="Load content/site/seed.json into an empty site")
    load.add_argument("--replace", action="store_true", help="clear projects, experience, skills and posts first")
    dump = site.add_parser("export", help="Print the content as JSON (seed.json's shape)")
    dump.add_argument("file", nargs="?", help="write it to this file instead")
    users = commands.add_parser("users", help="Manage users from the server").add_subparsers(dest="action",
                                                                                          required=True)
    users.add_parser("list", help="Everyone, with their role")
    for name, help_text in (("create-admin", "Add an admin (for headless installs; locks the setup wizard)"),
                            ("create", "Add a user"),
                            ("reset-password", "Set someone's password and lift a lockout"),
                            ("deactivate", "Stop someone signing in, and sign them out")):
        aliases = ["set-password"] if name == "reset-password" else []
        action = users.add_parser(name, help=help_text, aliases=aliases)
        action.add_argument("username")
        if name != "deactivate":
            action.add_argument("--password-stdin", action="store_true", help="read the password from stdin")
        if name == "create":
            action.add_argument("--role", choices=["admin", "staff"], default="staff")
    setup = commands.add_parser("setup", help="The first-run setup wizard").add_subparsers(dest="action",
                                                                                        required=True)
    setup.add_parser("status", help="Whether the wizard is open (no admin yet)")
    setup.add_parser("code", help="Print the one-time setup code the wizard asks for")
    reset = setup.add_parser("reset", help="Open the wizard again: disable every account, keep all data")
    reset.add_argument("--keep-data", action="store_true", required=True,
                       help="Required: content stays; accounts are disabled, never deleted")
    mcp = commands.add_parser("mcp", help="Tokens for AI clients: create, list, revoke; or stdio", add_help=False)
    mcp.add_argument("rest", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    if args.command == "validate":
        return validate()
    cfg = load_config()
    if args.command == "db":
        return db_command(cfg, args)
    if args.command == "backup":
        return backup_command(cfg, args)
    if args.command == "users":
        return users_command(cfg, args)
    if args.command == "site":
        return site_command(cfg, args)
    if args.command == "setup":
        return setup_command(cfg, args)
    if args.command == "mcp":
        return mcp_command(cfg, args.rest)
    if args.command == "config":
        print(json.dumps(cfg.public(), indent=2))
    else:
        paths = cfg.paths
        for name in ("root", "content", "var", "configs", "data", "db", "backups", "logs", "uploads", "web_dist"):
            print(f"{name}: {getattr(paths, name)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
