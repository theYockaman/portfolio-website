# Changelog

Changes to Portfolio, newest first.

## Unreleased

- Rebuilt the site on AppTemplate 0.2.0 (see `TEMPLATE_VERSION`), replacing the Flask app.
- Public pages, server-rendered: first screen with résumé and contact, featured work (problem, what I built,
  result), experience timeline, grouped skills, all projects, a blog hidden until it has posts, project pages,
  Open Graph, JSON-LD, sitemap and robots.txt. Dark and light themes, mobile-first, printable.
- The admin at `/admin/` (React on `@theyockaman/ui`): profile, projects, experience, skills, posts, uploads,
  messages, and a checklist of placeholders still to fill in.
- Contact form with a honeypot and rate limits, delivered to notifications-kit by webhook with email as the
  fallback.
- Starter content (`portfolio site seed`) with `{{fill: ...}}` placeholders for what only Nathan knows.
- Production: `infra/prod` (Caddy with automatic HTTPS, the api and the worker), `scripts/deploy/deploy.sh`
  (build, send over SSH, run, back up) and `docs/deploy.md`.
- Removed the template's desktop, iOS and Android apps.
