# integrations

Wrappers around outside programs and services (a CLI tool, a Docker image, a vendor API), one folder each. A
feature calls an integration; an integration never imports a feature. Each raises on failure and leaves retries to
the caller.

## Folder contents

- [github/](github/README.md) - Read public data from GitHub's REST and GraphQL APIs (`urllib`).
- [feeds/](feeds/README.md) - Read public posts from RSS and Atom feeds and Bluesky's public API (`urllib`).
- [email/](email/README.md) - Send an email over SMTP (`smtplib`), plain text with an HTML part.
- [ntfy/](ntfy/README.md) - Publish a push message to an ntfy server (`urllib`).
- [webhook/](webhook/README.md) - POST a JSON body to a URL with an optional bearer token (`urllib`).
