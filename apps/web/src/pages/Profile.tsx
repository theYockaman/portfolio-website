/** The profile: the first screen of the site, the About text, links, photo, résumé and accent color. */
import { Button, Card, ColorPicker, Input, PageHeader, Spinner, Textarea, VStack, useToast } from "@theyockaman/ui";
import { useEffect, useState, type FormEvent } from "react";
import { api, type Profile } from "../api";
import { LinksField, ListField, UploadPicker, useUploads } from "../components/fields";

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

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!profile) return;
    setBusy(true);
    try {
      setProfile(await api.saveProfile(profile));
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
        <PageHeader title="Profile" description="The first screen of your site, and the About section."
          actions={<Button type="submit" variant="primary" loading={busy}>Save</Button>} />
        <Card title="First screen">
          <VStack gap={4}>
            <Input label="Name" required value={profile.name} onChange={(e) => set({ name: e.target.value })} />
            <Input label="Pitch" hint="One line under your name." value={profile.pitch}
              onChange={(e) => set({ pitch: e.target.value })} />
            <ListField label="Roles" hint="One per line, e.g. Software engineering." value={profile.roles}
              onChange={(roles) => set({ roles })} rows={3} />
            <Input label="Availability" hint='e.g. "Open to new roles". Leave empty to hide.' value={profile.availability}
              onChange={(e) => set({ availability: e.target.value })} />
            <Input label="Location" hint='e.g. "Des Moines, IA · open to remote".' value={profile.location}
              onChange={(e) => set({ location: e.target.value })} />
            <Input label="Email" type="email" hint="Shown on the site as a mailto link. Leave empty to hide it."
              value={profile.email} onChange={(e) => set({ email: e.target.value })} />
            <LinksField value={profile.links} onChange={(links) => set({ links })} />
          </VStack>
        </Card>
        <Card title="Files">
          <VStack gap={4}>
            <UploadPicker label="Résumé (PDF)" hint='The "Download résumé" button serves this file.' accept="application/pdf"
              value={profile.resume} onChange={(resume) => set({ resume })} uploads={uploads} reload={reload} />
            <UploadPicker label="Photo" hint="Used for social cards when a page has no screenshot."
              accept="image/png,image/jpeg,image/webp" value={profile.photo} onChange={(photo) => set({ photo })}
              uploads={uploads} reload={reload} />
          </VStack>
        </Card>
        <Card title="About">
          <Textarea label="About you" hint="Markdown: **bold**, [links](https://...), blank lines between paragraphs."
            rows={8} autoResize value={profile.about} onChange={(e) => set({ about: e.target.value })} />
        </Card>
        <Card title="Look and search">
          <VStack gap={4}>
            <ColorPicker label="Accent color" value={profile.accent} onChange={(accent: string) => set({ accent })} />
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
