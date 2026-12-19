# feeds

Reads public posts with the standard library, without signing in anywhere: `rss(url)` for any RSS 2.0 or Atom
feed (DEV, Medium, Hashnode, Substack, a Mastodon profile's `.rss`, a YouTube channel's feed) and
`bluesky(handle)` for a Bluesky profile's public posts from `public.api.bsky.app`. Both return plain-text items
(`title`, `url`, `published`, `summary`, `image`) and raise `ConnectionError` on any failure.

Feeds are untrusted: answers are capped at 2 MB, documents with a DOCTYPE are refused, HTML is reduced to text,
and only http(s) links are kept. The site feature caches what it reads (`site_feed_cache`), so pages never wait on
a feed.

## Folder contents

- [__init__.py](__init__.py) - `get`, `parse`, `rss`, `bluesky`, `text`.

Tests never fetch a feed: they replace `get` (or `rss` and `bluesky`) with fakes.
