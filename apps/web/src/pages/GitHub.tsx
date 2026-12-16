/**
 * GitHub: the username whose public repositories the home page shows, and which of them to leave off. The site
 * refreshes from GitHub hourly; "Refresh now" does it at once. Private repositories never come from GitHub: add
 * them as projects instead.
 */
import {
  Alert, Badge, Button, Card, Checkbox, EmptyState, HStack, Input, PageHeader, Spinner, VStack, useToast,
} from "@theyockaman/ui";
import { useEffect, useState, type FormEvent } from "react";
import { api, type GitHubStatus, type Profile } from "../api";

function when(stamp: string | null): string {
  if (!stamp) return "never";
  const date = new Date(stamp);
  return Number.isNaN(date.getTime()) ? stamp : date.toLocaleString();
}

export function GitHubPage() {
  const toast = useToast();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [status, setStatus] = useState<GitHubStatus | null>(null);
  const [username, setUsername] = useState("");
  const [busy, setBusy] = useState<"" | "save" | "refresh">("");
  useEffect(() => {
    api.profile().then((found) => { setProfile(found); setUsername(found.github_username); },
      (e) => toast.error(e.message));
    api.github().then(setStatus, (e) => toast.error(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  if (!profile || !status) return <Spinner label="Loading" />;

  async function saveProfile(change: Partial<Profile>): Promise<Profile | null> {
    if (!profile) return null;
    try {
      const saved = await api.saveProfile({ ...profile, ...change });
      setProfile(saved);
      return saved;
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      return null;
    }
  }

  async function refresh() {
    setBusy("refresh");
    try {
      const found = await api.githubRefresh();
      setStatus(found);
      if (found.error) toast.error(found.error);
      else toast.success(`Found ${found.repos.length} public repositories`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy("");
    }
  }

  async function saveUsername(event: FormEvent) {
    event.preventDefault();
    setBusy("save");
    const saved = await saveProfile({ github_username: username.trim() });
    setBusy("");
    if (saved) {
      setUsername(saved.github_username);
      await refresh();
    }
  }

  const hidden = new Set(profile.github_hidden.map((name) => name.toLowerCase()));
  async function toggle(name: string, show: boolean) {
    const next = show ? profile!.github_hidden.filter((n) => n.toLowerCase() !== name.toLowerCase())
      : [...profile!.github_hidden, name];
    await saveProfile({ github_hidden: next });
  }

  const listed = status.repos.filter((repo) => !repo.fork && !repo.archived);
  const shown = listed.filter((repo) => !hidden.has(repo.name.toLowerCase())).length;
  const stale = status.username !== profile.github_username;
  return (
    <VStack gap={6}>
      <PageHeader title="GitHub"
        description="Your public repositories, pinned repositories and contributions, on the home page." />
      <Card title="Account">
        <form onSubmit={saveUsername}>
          <VStack gap={4}>
            <HStack gap={2} align="end" wrap>
              <div style={{ flex: "1 1 16rem" }}>
                <Input label="GitHub username" hint="Leave empty to hide the GitHub section." value={username}
                  pattern="@?[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}" placeholder="theYockaman"
                  onChange={(e) => setUsername(e.target.value)} />
              </div>
              <Button type="submit" variant="primary" loading={busy === "save"}
                disabled={username.trim().replace(/^@/, "") === profile.github_username}>Save</Button>
              <Button variant="secondary" leftIcon="refresh" loading={busy === "refresh"}
                disabled={!profile.github_username} onClick={() => void refresh()}>Refresh now</Button>
            </HStack>
            <p className="muted small">
              Last fetched: {when(status.fetched_at)}. The site checks GitHub every hour.
              {status.has_calendar ? " Pinned repositories and the contribution calendar are on."
                : " For pinned repositories and the contribution calendar, set PORTFOLIO_GITHUB__TOKEN (docs/deploy.md)."}
            </p>
            {status.error && (
              <Alert variant="danger" title="GitHub couldn't be read">
                {status.error}. The site keeps showing what it had.
              </Alert>
            )}
          </VStack>
        </form>
      </Card>
      <Card title="Repositories on the site">
        {stale && profile.github_username ? (
          <EmptyState icon="refresh" title="Not fetched yet" description="Select Refresh now to load the repositories." />
        ) : listed.length === 0 ? (
          <EmptyState icon="github" title="No public repositories yet" />
        ) : (
          <VStack gap={3}>
            <p className="muted">
              {shown} of {listed.length} shown. Untick one to leave it off. Forks and archived repositories never
              show, and private ones never come from GitHub: add those as projects.
            </p>
            <ul className="rows" aria-label="Repositories">
              {listed.map((repo) => (
                <li key={repo.name} className="row">
                  <div className="row-main">
                    <Checkbox label={repo.name} checked={!hidden.has(repo.name.toLowerCase())}
                      onChange={(e) => void toggle(repo.name, e.target.checked)} />
                    {repo.description && <span className="muted small">{repo.description}</span>}
                  </div>
                  {status.pinned.includes(repo.name) && <Badge variant="primary">Pinned</Badge>}
                </li>
              ))}
            </ul>
          </VStack>
        )}
      </Card>
    </VStack>
  );
}
