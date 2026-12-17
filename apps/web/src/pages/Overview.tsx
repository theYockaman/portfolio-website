/** Overview: what's left to fill in before going live, and whether contact messages can reach you. */
import { Alert, Badge, Card, EmptyState, PageHeader, Spinner, VStack } from "@theyockaman/ui";
import { useEffect, useState } from "react";
import { api, type ContactStatus, type Placeholder } from "../api";

export function OverviewPage({ unread }: { unread: number }) {
  const [items, setItems] = useState<Placeholder[] | null>(null);
  const [contact, setContact] = useState<ContactStatus | null>(null);
  useEffect(() => {
    api.placeholders().then(setItems, () => setItems([]));
    api.contactStatus().then(setContact, () => setContact(null));
  }, []);
  const groups = new Map<string, Placeholder[]>();
  for (const item of items ?? []) groups.set(item.where, [...(groups.get(item.where) ?? []), item]);

  return (
    <VStack gap={6}>
      <PageHeader title="Overview" description="Everything the public site shows is edited here." />
      {contact && !contact.webhook && !contact.email && (
        <Alert variant="warning" title="Contact messages only reach this page">
          Set <code>contact.webhook_url</code> (notifications-kit) or <code>contact.email_to</code> with SMTP so new
          messages reach you. See docs/deploy.md.
        </Alert>
      )}
      {unread > 0 && (
        <Alert variant="info" title={`${unread} unread message${unread === 1 ? "" : "s"}`}>
          <a href="#/messages">Open your messages</a>
        </Alert>
      )}
      <Card title="Before you go live" subtitle="Placeholders still on the site. Each one links to where you fix it.">
        {items === null ? (
          <Spinner label="Loading" />
        ) : items.length === 0 ? (
          <EmptyState icon="check-circle" title="Nothing left to fill in" description="Every placeholder is done." compact />
        ) : (
          <VStack gap={4}>
            <p className="muted">
              <Badge variant="warning">{items.length}</Badge> to do. In text, a placeholder looks like{" "}
              <code>{"{{fill: what to write}}"}</code>; replace the whole thing.
            </p>
            {[...groups.entries()].map(([where, list]) => (
              <section key={where} className="todo">
                <h2 className="todo-title"><a href={list[0]?.link}>{where}</a></h2>
                <ul>
                  {list.map((item, index) => <li key={index}>{item.what}</li>)}
                </ul>
              </section>
            ))}
          </VStack>
        )}
      </Card>
    </VStack>
  );
}
