/** Sign in with a username and password. When nobody can sign in yet, says how to make the admin on the server. */
import { Alert, Button, Card, Input, VStack } from "@theyockaman/ui";
import { useEffect, useState, type FormEvent } from "react";
import { api, type User } from "../api";

export function SignInPage({ onSignedIn }: { onSignedIn: (user: User) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<{ users: boolean } | false | null>(null);

  useEffect(() => {
    api.status().then(setStatus, () => setStatus(false));
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onSignedIn(await api.login(username, password));
    } catch (e) {
      setPassword("");
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="signin">
      <Card title={<h1 className="signin-title">Portfolio admin</h1>} subtitle="Sign in to edit your site.">
        <form onSubmit={submit}>
          <VStack gap={4}>
            {status === false && <Alert variant="danger">The API didn't answer. Check that it's running.</Alert>}
            {status && !status.users && (
              <Alert variant="info" title="No admin yet">
                On the server, run <code>portfolio users create-admin &lt;username&gt;</code>.
              </Alert>
            )}
            {error && <Alert variant="danger" role="alert">{error}</Alert>}
            <Input label="Username" name="username" autoComplete="username" required value={username}
              onChange={(e) => setUsername(e.target.value)} />
            <Input label="Password" name="password" type="password" autoComplete="current-password" required
              value={password} onChange={(e) => setPassword(e.target.value)} />
            <Button type="submit" variant="primary" loading={busy} fullWidth>Sign in</Button>
            <a className="small" href="/">← Back to the site</a>
          </VStack>
        </form>
      </Card>
    </main>
  );
}
