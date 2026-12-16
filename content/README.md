# content

Versioned data, not code: schedules, seed data, templates and anything else the app reads that people edit. Code
lives in `packages/` and `apps/`; `portfolio.core.paths` (`cfg.paths.content`, `.schedules`) is how it finds these
files. Runtime output never goes here; it goes to `var/`. `PORTFOLIO_ROOT` points the app at another checkout.

The worker reads `schedules.toml` at startup, so restart it after editing. Check your edits first:

```sh
uv run portfolio validate                      # schedules parse, every feature imports
uv run pytest scripts/tests/test_content.py   # every TOML file parses, schedules are well formed
```

## Folder contents

- [site/](site/seed.json) - The starter content: `seed.json` (profile, projects, experience, skills, a draft post)
  and the screenshots it names in `images/`. `uv run portfolio site seed` loads it into an empty site; after that
  the content lives in the database and is edited in the admin.
- [schedules.toml](schedules.toml) - Worker schedules: `[[schedules]]` with `name`, `job` (a job kind from a
  feature's `jobs.py`) and `every_minutes`. `notes-count` is the example; `daily-backup` runs `backups.snapshot`
  once a day (see [backups](../packages/portfolio/src/portfolio/features/backups/README.md)); `deliver-notifications` sends
  due email and push every minute (see [notifications](../packages/portfolio/src/portfolio/features/notifications/README.md));
  `deliver-contact-messages` sends contact messages every minute and `daily-uploads-archive` archives uploads.
