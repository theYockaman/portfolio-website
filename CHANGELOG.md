# Changelog

Changes to Portfolio, newest first.

## Unreleased

- Redesigned public site, on ui-kit's tokens and the layout of its `PortfolioPage`: a sticky bar, a first screen
  with the headline, roles, an "Open to …" badge, Hire me / Résumé / Book a call, profile icons, facts counted
  from the content and a Now card; then your story and interests, selected work with outcomes, an experience
  timeline, skills with levels, Activity, writing and a contact section. Light and dark, mobile first.
- Profile: an "open to work" switch with the roles you want and remote, hybrid or on-site; a scheduling link
  (Calendly or Cal.com) for a "Book a call" button; what you're focused on now; interests outside work. The
  accent color can be left empty to use ui-kit's.
- Skills have optional levels (expert, advanced, working knowledge, learning), shown with the years and project
  counts the site's jobs and projects back them with.
- `/cv`: a print-friendly résumé made from the content. `/resume` opens it when no PDF is uploaded.
- Social: a new admin page for your profiles. LinkedIn, GitHub, X, Bluesky, Mastodon, YouTube, Instagram, DEV,
  Medium, Hashnode, Stack Overflow or any link show as icons. Ticked ones show their latest public posts
  (Bluesky, Mastodon, DEV, Medium, Hashnode, Substack, YouTube or any RSS or Atom feed), read hourly by the
  worker (`site.feeds_refresh`) and cached, so pages stay fast when a feed is down. LinkedIn, Instagram and X stay
  links: they have no public feed, and nothing is scraped.
- Share links on projects and posts (LinkedIn, X, Bluesky, Reddit, Hacker News, email, Copy link): plain links, no
  tracking scripts.
- Search and social cards: Twitter card tags, a JSON-LD graph with a fuller `Person` plus each page's
  `CreativeWork` or `BlogPosting`, and last-changed dates in the sitemap.
- The checklist (admin overview and the MCP `get_site_checklist` tool) also asks for a headline, open-to-work
  roles and places, a scheduling link, your current focus, interests, skill levels and live posts; the optional
  ones say so.
- The Docker stack's network has a fixed subnet (`PORTFOLIO_SUBNET`, default `10.253.190.0/24`), so it starts on a machine where Docker's default address pools are used up.
- MCP tools: AI clients such as Winston can see what's left to fill in, read the site's items and contact messages, mark messages read, retry delivery and save blog drafts. Admins only; off until `PORTFOLIO_MCP__ENABLED=true`; tokens per client with `portfolio mcp create`.
- The real utilities-kit (a vendored wheel) replaces the stand-in in `packages/utilities-kit`.
- First-run setup wizard (from AppTemplate's, not yet released there): a new install prints a one-time setup code
  and `/setup` makes the admin in the browser (admin account, site name and time zone, an optional GitHub
  username), then signs you in and locks for good. `install.sh`, `install.ps1` and `deploy.sh setup` no longer ask
  for an admin; they print the `/setup` address and the code. Sign-up is off. New CLI: `portfolio setup
  status|code` and `portfolio users reset-password`; `create-admin` still works and locks the wizard.
- `portfolio setup reset --keep-data` hands a running install back to the wizard: every account is disabled (none
  deleted), sessions end, API tokens are revoked, and all content stays. The wizard then offers "Existing data
  found": take over the old admin account, or start fresh.
- Passwords need 8 characters or more (`[auth] min_password_length`, never below 8); the wizard and the Account
  page show the server's number.
- Works over plain http on a tailnet (`http://my-pc:8190`): a browser write's Origin may match the request's
  Host, and the session cookie is Secure only over https. New `allowed_hosts` (empty: any). The setup banner shows
  the host's port in Docker.
- Fixed: after signing in, the admin said "Signed in as" with no name until you reloaded.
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
- LinkedIn: import your LinkedIn data export (profile, positions, education, skills, certifications) from the
  admin's Import page, with a preview. Re-imports update what you haven't touched, keep what you edited (or
  replace it, if you tick the box) and don't bring back what you deleted. `docs/linkedin-import.md`.
- GitHub: the home page shows the profile's public repositories (pinned or recently updated, with stars,
  languages and dates) and, with `PORTFOLIO_GITHUB__TOKEN`, pinned repositories and a contribution heatmap.
  Cached and refreshed hourly by the worker; forks, archived and hidden repositories are left out, private ones
  never come from GitHub.
- Education, certifications and media (YouTube and Vimeo play in place, in their privacy modes; other links show
  as links, with a keyless oEmbed lookup for titles).
- Profiles elsewhere show as platform icons with `rel="me"` and in the JSON-LD `sameAs`.
- Contact: a webhook that refuses a message (a 4xx other than 408/429) sends it by email at once instead of
  retrying.
- Static files' links carry a content hash, so a deploy never leaves visitors on old CSS.
- Ports: the API on 8190 and the admin's dev server on 5220.
