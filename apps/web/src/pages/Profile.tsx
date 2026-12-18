/**
 * The profile: the first screen of the site (headline, roles, "open to" status, scheduling link), what you're
 * focused on now, interests outside work, the About text, photo, résumé and accent color. Social profile links
 * and their live posts are on the Social page.
 */
import {
  Button, Card, Checkbox, ColorPicker, HStack, IconButton, Input, PageHeader, Spinner, Switch, Textarea, VStack, useToast,
} from "@theyockaman/ui";
import { useEffect, useState, type FormEvent } from "react";
import { api, type Interest, type Profile, type WorkMode } from "../api";
import { ListField, UploadPicker, useUploads } from "../components/fields";

const MODES: { value: WorkMode; label: string }[] = [
  { value: "remote", label: "Remote" }, { value: "hybrid", label: "Hybrid" }, { value: "onsite", label: "On-site" },
];

/** ui-kit's accent, read from the page's tokens: what the site uses when no accent is set. */
function kitAccent(): string {
  return getComputedStyle(document.documentElement).getPropertyValue("--yk-color-primary").trim();
}

export function ProfilePage() {
  const toast = useToast();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [busy, setBusy] = useState(false);
  const [uploads, reload] = useUploads();
  useEffect(() => {
    api.profile().then(setProfile, (e) => toast.error(String(e.message ?? e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  if (!profile) return <Spinner label="Loading" />;
  const set = (change: Partial<Profile>) => setProfile({ ...profile, ...change });
  const setMode = (mode: WorkMode, on: boolean) =>
    set({ work_modes: MODES.map((m) => m.value).filter((m) => (m === mode ? on : profile.work_modes.includes(m))) });
  const setInterest = (index: number, change: Partial<Interest>) =>
    set({ interests: profile.interests.map((item, i) => (i === index ? { ...item, ...change } : item)) });

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!profile) return;
    setBusy(true);
    try {
      setProfile(await api.saveProfile({ ...profile, interests: profile.interests.filter((i) => i.title.trim()) }));
      toast.success("Profile saved");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save}>
      <VStack gap={6}>
        <PageHeader title="Profile" description="The first screen of your site, what you're open to, and your story."
          actions={<Button type="submit" variant="primary" loading={busy}>Save</Button>} />
        <Card title="First screen">
          <VStack gap={4}>
            <Input label="Name" required value={profile.name} onChange={(e) => set({ name: e.target.value })} />
            <Textarea label="Headline" rows={2} autoResize maxLength={200} showCount
              hint="One line on what you do and for whom: the first thing a recruiter reads."
              value={profile.pitch} onChange={(e) => set({ pitch: e.target.value })} />
            <ListField label="Roles" hint="One per line, e.g. Software engineering. Shown as tags under the headline."
              value={profile.roles} onChange={(roles) => set({ roles })} rows={3} />
            <Input label="Location" hint='e.g. "Des Moines, IA".' value={profile.location}
              onChange={(e) => set({ location: e.target.value })} />
            <Input label="Email" type="email" hint="Shown on the site as a mailto link. Leave empty to hide it."
              value={profile.email} onChange={(e) => set({ email: e.target.value })} />
          </VStack>
        </Card>
        <Card title="Open to work">
          <VStack gap={4}>
            <Switch label="Show that I'm open to work" checked={profile.open_to_work}
              onChange={(e) => set({ open_to_work: e.target.checked })} />
            <p className="muted small">
              On: a green "Open to …" badge on the first screen and by the contact form, and the main button says
              "Hire me". Off: the badge shows the availability line below, if any.
            </p>
            <ListField label="Roles I'm open to" hint="One per line, e.g. Backend engineer." rows={3}
              value={profile.open_roles} onChange={(open_roles) => set({ open_roles })} />
            <fieldset className="plain-fieldset">
              <legend>Where</legend>
              <HStack gap={4} wrap>
                {MODES.map((mode) => (
                  <Checkbox key={mode.value} label={mode.label} checked={profile.work_modes.includes(mode.value)}
                    onChange={(e) => setMode(mode.value, e.target.checked)} />
                ))}
              </HStack>
            </fieldset>
            <Input label="Availability" hint='e.g. "Available from March" or "Open to new roles". Leave empty to hide.'
              value={profile.availability} onChange={(e) => set({ availability: e.target.value })} />
            <Input label="Scheduling link" type="url" placeholder="https://cal.com/you"
              hint='A Calendly or Cal.com page. Adds a "Book a call" button. Leave empty to hide it.'
              value={profile.scheduling_url} onChange={(e) => set({ scheduling_url: e.target.value })} />
          </VStack>
        </Card>
        <Card title="Now and outside work">
          <VStack gap={4}>
            <Textarea label="What you're focused on now" rows={3} autoResize
              hint="A line or two, Markdown. Shown in the Now card on the first screen; without it, your current job shows."
              value={profile.focus} onChange={(e) => set({ focus: e.target.value })} />
            <VStack gap={2}>
              <strong>Interests outside work</strong>
              <p className="muted small">Shown next to your story. A title, and a line about it if you like.</p>
              {profile.interests.map((interest, index) => (
                <HStack key={index} gap={2} align="end" wrap>
                  <div style={{ flex: "0 1 12rem" }}>
                    <Input label="Interest" value={interest.title} onChange={(e) => setInterest(index, { title: e.target.value })} />
                  </div>
                  <div style={{ flex: "1 1 16rem" }}>
                    <Input label="A line about it" value={interest.note} onChange={(e) => setInterest(index, { note: e.target.value })} />
                  </div>
                  <IconButton icon="trash" label={`Remove ${interest.title || "interest"}`} variant="ghost"
                    onClick={() => set({ interests: profile.interests.filter((_, i) => i !== index) })} />
                </HStack>
              ))}
              <div>
                <Button variant="secondary" size="sm" leftIcon="plus"
                  onClick={() => set({ interests: [...profile.interests, { title: "", note: "" }] })}>Add interest</Button>
              </div>
            </VStack>
          </VStack>
        </Card>
        <Card title="About">
          <Textarea label="Your story" hint="Markdown: **bold**, [links](https://...), blank lines between paragraphs. Also the résumé's summary."
            rows={8} autoResize value={profile.about} onChange={(e) => set({ about: e.target.value })} />
        </Card>
        <Card title="Files">
          <VStack gap={4}>
            <UploadPicker label="Résumé (PDF)" accept="application/pdf"
              hint='The "Download résumé" button serves this file. Without one, it opens the résumé page made from your content (/cv).'
              value={profile.resume} onChange={(resume) => set({ resume })} uploads={uploads} reload={reload} />
            <UploadPicker label="Photo" hint="Shown on the first screen and used for social cards."
              accept="image/png,image/jpeg,image/webp" value={profile.photo} onChange={(photo) => set({ photo })}
              uploads={uploads} reload={reload} />
          </VStack>
        </Card>
        <Card title="Look and search">
          <VStack gap={4}>
            <HStack gap={2} align="end" wrap>
              <ColorPicker label="Accent color" value={profile.accent || kitAccent()}
                onChange={(accent: string) => set({ accent })} />
              <Button variant="ghost" disabled={!profile.accent} onClick={() => set({ accent: "" })}>Use ui-kit's color</Button>
            </HStack>
            <p className="muted small">{profile.accent ? "Your color replaces ui-kit's accent on the site." : "The site uses ui-kit's accent."}</p>
            <Textarea label="Search description" hint="What search engines and link previews show. About 155 characters."
              rows={3} maxLength={300} showCount value={profile.seo_description}
              onChange={(e) => set({ seo_description: e.target.value })} />
          </VStack>
        </Card>
        <div><Button type="submit" variant="primary" loading={busy}>Save</Button></div>
      </VStack>
    </form>
  );
}
