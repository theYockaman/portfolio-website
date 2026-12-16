# contact

The public contact form and getting its messages to you.

## Sending

`POST /contact` (the plain HTML form; redirects back to `/#contact`) and `POST /api/contact` (JSON, used by the
page's script: 202, 422 or 429). Fields: `name`, `email`, `message`, and `website`, a honeypot hidden from people:
a filled-in honeypot gets a normal-looking answer and is dropped.

Limits (`[contact]`): `per_ip_limit` messages per sender in `per_ip_window_minutes`, `hourly_limit` from everyone,
and `max_length` characters. Senders are kept as a hash for the limits, not as an address. Behind Caddy in production,
`trust_forwarded_for = true` takes the sender from `X-Forwarded-For`; leave it off anywhere else.

## Delivery

Every message is stored first (`contact_messages`), then delivered right away in the background and retried by the
worker's `contact.deliver` job every minute, with backoff, up to `max_attempts`:

1. **Webhook** (`webhook_url`, `webhook_token`): a notifications-kit event, `POST /api/events` with
   `Authorization: Bearer <token>`:

   ```json
   {"kind": "contact.message", "title": "Portfolio: message from <name>", "body": "<name> <email>\n\n<message>",
    "priority": "normal", "link": "<public_url>/admin/#/messages", "tags": ["portfolio", "contact"],
    "needs_you": true, "dedupe_key": "portfolio-contact-<id>"}
   ```

   notifications-kit answers `{id, duplicate, deliveries}`; the dedupe key makes retries safe.
2. **Email** (`email_to`, with `[notifications.email]` SMTP settings), once the webhook has failed
   `webhook_attempts` times or when no webhook is set. Reply-To is the sender.
3. Neither set: the message is `stored` and waits in the admin.

Admins read, mark, retry and delete messages at `/api/contact/messages`; `/api/contact/status` says which channels
are set.

## Folder contents

- [models.py](models.py) - `contact_messages`. [service.py](service.py) - Checks, limits and delivery state.
- [delivery.py](delivery.py) - The webhook and email senders. [routes.py](routes.py) - Public and admin routes.
- [jobs.py](jobs.py) - `contact.deliver`.
