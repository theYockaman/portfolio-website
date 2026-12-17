# Putting the portfolio online

This guide takes you from nothing to `https://your-domain` on a small rented server (a VPS). You do the buying and
the accounts; the scripts do the rest. Budget about an hour the first time, and a few dollars a month.

What you'll end up with: one Linux server running three containers. **Caddy** answers on ports 80 and 443 and
gets free HTTPS certificates from Let's Encrypt (and renews them). The **api** serves the site and the admin. The
**worker** delivers contact messages and takes a daily backup. You build the app on your own computer and the
deploy script sends it over SSH; nothing is built on the server.

## 1. Buy a server

Any VPS provider works (for example Hetzner, DigitalOcean, Vultr or Linode). Pick:

- **Image:** Ubuntu 24.04 LTS.
- **Size:** the smallest is plenty: 1 CPU, 1–2 GB of memory, 20+ GB of disk.
- **CPU type:** x86 (Intel or AMD) is the default the deploy script builds for. If you pick an ARM server, set
  `PORTFOLIO_PLATFORM=linux/arm64` in step 5.
- **SSH key:** add your public key when the provider asks (step 2 makes one if you don't have it).

Write down the server's **public IPv4 address**.

## 2. An SSH key on your computer

If `~/.ssh/id_ed25519.pub` doesn't exist yet, make one (PowerShell or Git Bash):

```sh
ssh-keygen -t ed25519 -C "portfolio deploy"
```

Press Enter for the default file, and choose a passphrase. Paste the contents of `~/.ssh/id_ed25519.pub` into
the provider's SSH key box (step 1). Then check you can log in:

```sh
ssh root@<server-ip>
```

## 3. Set the server up (once)

Logged in as `root`, make a user for deploys, install Docker and turn on the firewall. Copy these lines one block
at a time:

```sh
# A deploy user that can run Docker, with your SSH key
adduser --disabled-password --gecos "" deploy
mkdir -p /home/deploy/.ssh && cp ~/.ssh/authorized_keys /home/deploy/.ssh/
chown -R deploy:deploy /home/deploy/.ssh && chmod 700 /home/deploy/.ssh

# Docker (the official script) and the folder the app lives in
curl -fsSL https://get.docker.com | sh
usermod -aG docker deploy
mkdir -p /srv/portfolio && chown deploy:deploy /srv/portfolio

# Firewall: SSH and the web only
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp && ufw allow 443/udp
ufw --force enable

# Security updates install themselves
apt-get update && apt-get install -y unattended-upgrades
```

Log out, and check the new user works: `ssh deploy@<server-ip> docker ps` should print an empty table.

Optional but recommended: turn off password logins. In `/etc/ssh/sshd_config` set `PasswordAuthentication no`,
then `systemctl restart ssh`. Keep your current session open until you've checked a new one still logs in.

## 4. Buy a domain and point it at the server

Buy a domain from any registrar (for example Cloudflare, Porkbun or Namecheap). In its DNS settings add:

| Type | Name | Value |
| --- | --- | --- |
| A | `@` (the bare domain) | the server's IPv4 address |
| A | `www` | the same address |

If the server has an IPv6 address, add matching `AAAA` records too. DNS takes a few minutes to an hour to
spread; `nslookup your-domain` shows the address once it has. If you use Cloudflare, leave the records as
**DNS only** (grey cloud) so Caddy can get its certificate.

## 5. Tell the deploy script about the server

On your computer, in the repository:

```sh
cp scripts/deploy/deploy.env.example scripts/deploy/deploy.env
```

Edit `scripts/deploy/deploy.env` and set `PORTFOLIO_SSH=deploy@<server-ip>`. That file is gitignored.

On Windows, run the script from **Git Bash** (it comes with Git for Windows), with Docker Desktop running.

## 6. First deploy

```sh
scripts/deploy/deploy.sh setup
```

It copies the Compose file and the Caddyfile to `/srv/portfolio`, then opens `/srv/portfolio/.env` on the server
in an editor. Set at least `PORTFOLIO_DOMAIN=your-domain` (no `https://`), save and close (in nano: Ctrl+O,
Enter, Ctrl+X). Contact settings can wait until step 7.

It then builds the image, sends it (a few minutes the first time), loads the starter content and starts everything.
Last, it prints the address of the **setup wizard**, `https://your-domain/setup`, and a one-time **setup code**.
Open that address right away (the first visit can take a minute while Caddy gets the certificate), type the code,
and make your admin account: a username and a password you choose there, in the browser. The wizard also asks the
site's name and time zone, and (optionally) your GitHub username. Finishing signs you in to the admin.

Until you finish, the wizard is open to anyone who has the code, which only the server's log and its data folder
hold. Once the admin exists the code stops working and the wizard is locked for good. Nobody else can sign up.
Lost the code? `scripts/deploy/deploy.sh ssh`, then `docker compose logs api` (or
`docker compose exec api python -m portfolio.core.cli setup code`).

![The setup wizard: the one-time code](screenshots/setup-1-welcome.png)

## 7. Contact messages

Messages always show up in the admin's **Messages** page. To get them as they arrive, set one or both of these in
`/srv/portfolio/.env` (`scripts/deploy/deploy.sh ssh`, then `nano .env`), then run `docker compose up -d`:

- **notifications-kit** (webhook): `PORTFOLIO_CONTACT__WEBHOOK_URL` is its events endpoint
  (`https://<its address>/api/events`), and `PORTFOLIO_CONTACT__WEBHOOK_TOKEN` a token made in notifications-kit
  for this site. The server must be able to reach notifications-kit: if it only runs on your home computer, put
  both on [Tailscale](https://tailscale.com) and use its tailnet address, or run notifications-kit on this server.
- **Email** (fallback, or on its own): `PORTFOLIO_CONTACT__EMAIL_TO` is where messages go. The
  `PORTFOLIO_NOTIFICATIONS__EMAIL__*` lines are the SMTP account that sends them: your mail provider's SMTP host,
  port 587, a username, an app password (not your login password) and a from address.

The admin's **Overview** says which of these are set. A message the webhook can't take after three tries goes by
email; the worker keeps retrying for a while either way. If notifications-kit refuses the message outright (a bad
or disabled token, say), it goes straight to email instead of retrying.

## 8. LinkedIn, GitHub and your other profiles

- **LinkedIn**: request your data export and import it on the admin's **Import** page. The steps are in
  [linkedin-import.md](linkedin-import.md). Run it again whenever your LinkedIn changes; your own edits are kept.
- **GitHub**: the admin's **GitHub** page holds your username (`theYockaman` to start) and which repositories to
  leave off. Public repositories show without anything else. For your pinned repositories and contribution
  calendar too, make a [fine-grained token](https://github.com/settings/personal-access-tokens/new) with no
  permissions at all (it only reads public data), put it in `.env` as `PORTFOLIO_GITHUB__TOKEN`, and run
  `docker compose up -d`. The site refreshes from GitHub every hour; **Refresh now** does it at once.
- **Other profiles** (X, Instagram, YouTube, Bluesky, and so on): add them as links on **Profile**. Each shows as
  its platform's icon and tells search engines the profiles are yours. Videos and posts you want on the page go on
  **Media**: YouTube and Vimeo links play in place, anything else shows as a link.

## 9. Fill in the placeholders

The starter content marks everything only you know with highlighted `{{fill: ...}}` text. The admin's
**Overview** lists each one with a link. Upload your résumé PDF and a photo on **Profile**, and screenshots on
each project.

## Updating

After changing the code (not the content: that's edited live in the admin), from your computer:

```sh
scripts/deploy/deploy.sh deploy
```

It builds, sends the new image, takes a backup, and restarts. The database migrates itself on start.

## Backups

The worker takes a database backup every day and archives the uploaded files, keeping a week of dailies and a
month of weeklies on the server. To keep a copy off the server too (do this regularly, and before big changes):

```sh
scripts/deploy/deploy.sh backup
```

It downloads `var/remote-backups/portfolio-<date>.tar.gz` (the database backups and the uploads). Keep it
somewhere besides your computer as well.

To restore, unpack it, copy the database backup and the uploads back in, and restore with the app stopped:

```sh
scripts/deploy/deploy.sh ssh
docker compose cp backups/<file> api:/app/var/backups/
docker compose cp uploads/. api:/app/var/uploads/
docker compose stop worker api
docker compose run --rm --no-deps api python -m portfolio.core.cli backup restore /app/var/backups/<file>
docker compose up -d
```

## When something's wrong

- **Logs:** `scripts/deploy/deploy.sh logs`.
- **No certificate / browser warning:** the domain's A record must point at the server, and ports 80 and 443 must
  be open (`ufw status`). Caddy retries on its own; `docker compose logs caddy` says why.
- **No admin yet, and no browser handy:** `docker compose exec api python -m portfolio.core.cli users create-admin
  <you>` in `/srv/portfolio` makes one in the terminal and locks the setup wizard.
- **Forgot the admin password:** `docker compose run --rm api python -m portfolio.core.cli users reset-password <you>`
  (it also lifts a lockout).
- **Contact messages not arriving:** the admin's **Messages** page shows each one's status and last error, with a
  **Retry** button.
