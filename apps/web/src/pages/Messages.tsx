/** Messages from the contact form: read them, reply by email, retry delivery, delete. */
import { Badge, Button, Card, EmptyState, HStack, PageHeader, Spinner, VStack, useConfirm, useToast } from "@theyockaman/ui";
import { useEffect, useState } from "react";
import { api, type Message } from "../api";

const STATUS: Record<Message["status"], { label: string; variant: "success" | "warning" | "danger" | "neutral" }> = {
  sent: { label: "Delivered", variant: "success" },
  pending: { label: "Sending", variant: "warning" },
  stored: { label: "Kept here only", variant: "neutral" },
  failed: { label: "Delivery failed", variant: "danger" },
};

export function MessagesPage({ onChange }: { onChange: () => void }) {
  const toast = useToast();
  const confirm = useConfirm();
  const [items, setItems] = useState<Message[] | null>(null);
  const load = () => {
    api.messages().then(setItems, (e) => toast.error(e.message));
  };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(load, []);

  const replace = (message: Message) => {
    setItems((items ?? []).map((m) => (m.id === message.id ? message : m)));
    onChange();
  };

  async function remove(message: Message) {
    if (!(await confirm({ title: `Delete the message from ${message.name}?`, confirmLabel: "Delete", destructive: true }))) return;
    await api.removeMessage(message.id);
    setItems((items ?? []).filter((m) => m.id !== message.id));
    onChange();
  }

  return (
    <VStack gap={6}>
      <PageHeader title="Messages" description="Everything sent through the contact form, newest first." />
      {items === null ? (
        <Spinner label="Loading" />
      ) : items.length === 0 ? (
        <EmptyState icon="inbox" title="No messages yet" bordered />
      ) : (
        items.map((message) => (
          <Card key={message.id} className={message.read ? "message read" : "message"}
            title={<span>{message.name} <span className="muted small">&lt;{message.email}&gt;</span></span>}
            subtitle={new Date(message.created_at).toLocaleString()}
            actions={<HStack gap={2}>{!message.read && <Badge variant="primary">New</Badge>}
              <Badge variant={STATUS[message.status].variant}>{STATUS[message.status].label}</Badge></HStack>}
            footer={
              <HStack gap={2} wrap>
                <Button size="sm" variant="secondary" leftIcon="reply"
                  onClick={() => (window.location.href = `mailto:${message.email}?subject=${encodeURIComponent("Re: your message")}`)}>
                  Reply
                </Button>
                <Button size="sm" variant="ghost" onClick={() => void api.markMessage(message.id, !message.read).then(replace)}>
                  Mark {message.read ? "unread" : "read"}
                </Button>
                {(message.status === "failed" || message.status === "stored") && (
                  <Button size="sm" variant="ghost" leftIcon="refresh"
                    onClick={() => void api.retryMessage(message.id).then((m) => { replace(m); toast.info("Queued to send again"); })}>
                    Send again
                  </Button>
                )}
                <Button size="sm" variant="ghost" leftIcon="trash" onClick={() => void remove(message)}>Delete</Button>
              </HStack>
            }>
            <p className="message-body">{message.body}</p>
            {message.last_error && <p className="muted small">Last error: {message.last_error}</p>}
          </Card>
        ))
      )}
    </VStack>
  );
}
