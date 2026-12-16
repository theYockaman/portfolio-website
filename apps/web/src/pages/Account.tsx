/** Your account: change your password. */
import { Button, Card, Input, PageHeader, VStack, useToast } from "@theyockaman/ui";
import { useState, type FormEvent } from "react";
import { api } from "../api";

export function AccountPage() {
  const toast = useToast();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [busy, setBusy] = useState(false);
  const mismatch = again.length > 0 && next !== again;

  async function save(event: FormEvent) {
    event.preventDefault();
    if (mismatch) return;
    setBusy(true);
    try {
      await api.changePassword(current, next);
      setCurrent("");
      setNext("");
      setAgain("");
      toast.success("Password changed");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <VStack gap={6}>
      <PageHeader title="Account" />
      <Card title="Change password">
        <form onSubmit={save}>
          <VStack gap={4}>
            <Input label="Current password" type="password" autoComplete="current-password" required value={current}
              onChange={(e) => setCurrent(e.target.value)} />
            <Input label="New password" type="password" autoComplete="new-password" required minLength={12} value={next}
              hint="At least 12 characters." onChange={(e) => setNext(e.target.value)} />
            <Input label="New password again" type="password" autoComplete="new-password" required value={again}
              error={mismatch ? "The passwords differ." : undefined} onChange={(e) => setAgain(e.target.value)} />
            <div><Button type="submit" variant="primary" loading={busy}>Change password</Button></div>
          </VStack>
        </form>
      </Card>
    </VStack>
  );
}
