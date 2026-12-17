# webhook

POSTs one JSON body to a URL with the standard library, with `Content-Type: application/json` and, when a token is
given, `Authorization: Bearer <token>`. Only `http` and `https` URLs are accepted. It returns the answer's JSON (or
an empty dict) and raises `ConnectionError` on any HTTP error, timeout or refused connection; the caller decides
about retries. The contact feature uses it to send messages to notifications-kit.

## Folder contents

- [__init__.py](__init__.py) - `request` (builds it, checks the URL) and `post` (sends it).

Tests never send: they replace `urllib.request.urlopen` with a fake.
