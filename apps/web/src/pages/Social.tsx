/**
 * Social: your profiles elsewhere (LinkedIn, GitHub, X, Bluesky, Mastodon, YouTube, Instagram, DEV, Medium,
 * Hashnode, Stack Overflow, any other link), shown as icons on the site, and which of them show their latest
 * public posts. Posts are read from public feeds hourly; nothing here signs in to any network.
 */
import { Alert, Badge, Button, Card, EmptyState, HStack, PageHeader, Spinner, VStack, useToast } from "@theyockaman/ui";
import { useEffect, useState, type FormEvent } from "react";
import { api, type FeedStatus, type Profile } from "../api";
import { LinksField } from "../components/fields";

function when(stamp: string | null): string {
  if (!stamp) return "not read yet";
  const date = new Date(stamp);
  return Number.isNaN(date.getTime()) ? stamp : `read ${date.toLocaleString()}`;
}

export function SocialPage() {
  const toast = useToast();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [feeds, setFeeds] = useState<FeedStatus[] | null>(null);
  const [busy, setBusy] = useState<"" | "save" | "refresh">("");
  useEffect(() => {
    api.profile().then(setProfile, (e) => toast.error(e.message));
    api.feeds().then(setFeeds, (e) => toast.error(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  if (!profile || !feeds) return <Spinner label="Loading" />;

  async function refresh() {
    setBusy("refresh");
    try {
      const found = await api.feedsRefresh();
      setFeeds(found);
      const failed = found.filter((f) => f.feed && f.error);
      if (failed.length) toast.error(`${failed.length} feed${failed.length === 1 ? "" : "s"} couldn't be read`);
      else toast.success("Feeds read");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy("");
    }
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!profile) return;
    setBusy("save");
    try {
      const saved = await api.saveProfile({ ...profile, links: profile.links.filter((l) => l.url.trim()) });
      setProfile(saved);
      toast.success("Profiles saved");
      setBusy("");
      await refresh();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      setBusy("");
    }
  }

  const live = feeds.filter((f) => f.feed);
  return (
    <form onSubmit={save}>
      <VStack gap={6}>
        <PageHeader title="Social" description="Your profiles elsewhere, and which ones show their latest posts on the site."
          actions={<Button type="submit" variant="primary" loading={busy === "save"}>Save</Button>} />
        <Card title="Your profiles">
          <VStack gap={4}>
            <p className="muted small">
              Each shows as its platform's icon and tells search engines it's you. Tick "Show my latest posts" to add
              recent posts to the Activity section: this works for Bluesky, Mastodon, DEV, Medium, Hashnode, Substack,
              YouTube (use your youtube.com/channel/UC… address) and any blog with an RSS or Atom feed. LinkedIn,
              Instagram and X have no public feed, so they stay links; nothing is scraped and you never sign in here.
            </p>
            <LinksField value={profile.links} onChange={(links) => setProfile({ ...profile, links })} />
          </VStack>
        </Card>
        <Card title="Live posts" actions={
          <Button variant="secondary" leftIcon="refresh" loading={busy === "refresh"} disabled={!live.length}
            onClick={() => void refresh()}>Read feeds now</Button>}>
          {live.length === 0 ? (
            <EmptyState icon="rss" title="No live posts yet"
              description='Tick "Show my latest posts" on a profile above, then save.' />
          ) : (
            <VStack gap={3}>
              <p className="muted small">The site reads these every hour and keeps the last good posts if a feed is down.</p>
              <ul className="rows" aria-label="Feeds">
                {live.map((feed) => (
                  <li key={feed.url} className="row">
                    <div className="row-main">
                      <HStack gap={2} align="center">
                        <strong>{feed.label || feed.platform}</strong>
                        {!feed.supported ? <Badge variant="warning">No feed</Badge>
                          : feed.error ? <Badge variant="danger">Failed</Badge>
                            : <Badge variant="success">{feed.count} posts</Badge>}
                      </HStack>
                      <span className="muted small">
                        {feed.supported ? `${feed.source} · ${when(feed.fetched_at)}` : feed.reason}
                      </span>
                      {feed.error && <Alert variant="danger">{feed.error}. The site keeps showing what it had.</Alert>}
                    </div>
                  </li>
                ))}
              </ul>
            </VStack>
          )}
        </Card>
      </VStack>
    </form>
  );
}
