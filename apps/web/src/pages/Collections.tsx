/**
 * Projects, experience, skills and posts: a list you can reorder, and an editor per item (#/projects/3, or
 * #/projects/new). Saving writes the whole item.
 */
import {
  Badge, Button, Card, EmptyState, HStack, IconButton, Input, PageHeader, Select, Spinner, Switch, Textarea, VStack,
  useConfirm, useToast,
} from "@theyockaman/ui";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  api, type CollectionName, type Collections, type Experience, type Post, type Project, type SkillGroup,
} from "../api";
import { ImagesField, ListField, useUploads } from "../components/fields";
import { KIND_LABELS, blankExperience, blankPost, blankProject, blankSkills, hasFill, move, slugify } from "../lib";

type Any = Collections[CollectionName];

const META: Record<CollectionName, { title: string; one: string; description: string; blank: () => Any; reorder: boolean }> = {
  projects: { title: "Projects", one: "project", reorder: true, blank: blankProject,
    description: "Featured ones show as cards under their group; the rest go in All projects." },
  experience: { title: "Experience", one: "job", reorder: true, blank: blankExperience,
    description: "The timeline, top to bottom. Lead each win with a number." },
  skills: { title: "Skills", one: "skill group", reorder: true, blank: blankSkills,
    description: "Grouped skills, in this order." },
  posts: { title: "Posts", one: "post", reorder: false, blank: blankPost,
    description: "The blog stays hidden until a post is published." },
};

function label(name: CollectionName, item: Any): string {
  if (name === "experience") return `${(item as Experience).role} · ${(item as Experience).company}`;
  if (name === "skills") return (item as SkillGroup).name;
  return (item as Project | Post).title;
}

function details(name: CollectionName, item: Any): ReactNode {
  const badges: ReactNode[] = [];
  if (name === "projects") {
    const p = item as Project;
    badges.push(<Badge key="k" variant="neutral">{KIND_LABELS[p.kind]}</Badge>);
    if (p.featured) badges.push(<Badge key="f" variant="primary">Featured</Badge>);
    if (!p.visible) badges.push(<Badge key="h" variant="neutral">Hidden</Badge>);
  }
  if (name === "posts") {
    const p = item as Post;
    badges.push(p.published ? <Badge key="p" variant="success">Published</Badge> : <Badge key="d">Draft</Badge>);
  }
  if (name === "skills") badges.push(<span key="s" className="muted small">{(item as SkillGroup).skills.length} skills</span>);
  if (hasFill(JSON.stringify(item))) badges.push(<Badge key="fill" variant="warning">Placeholders</Badge>);
  return badges;
}

export function CollectionPage({ name, id }: { name: CollectionName; id?: string }) {
  if (id) return <Editor key={`${name}/${id}`} name={name} id={id === "new" ? null : Number(id)} />;
  return <ListView key={name} name={name} />;
}

function ListView({ name }: { name: CollectionName }) {
  const toast = useToast();
  const confirm = useConfirm();
  const meta = META[name];
  const [items, setItems] = useState<Any[] | null>(null);
  useEffect(() => {
    api.list(name).then(setItems, (e) => toast.error(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [name]);

  async function reorder(from: number, to: number) {
    if (!items) return;
    const next = move(items, from, to);
    setItems(next);
    try {
      setItems(await api.reorder(name, next.map((item) => item.id!)));
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    }
  }

  async function remove(item: Any) {
    if (!(await confirm({ title: `Delete "${label(name, item)}"?`, description: "This can't be undone.",
      confirmLabel: "Delete", destructive: true }))) return;
    await api.remove(name, item.id!);
    setItems((items ?? []).filter((other) => other.id !== item.id));
    toast.success("Deleted");
  }

  return (
    <VStack gap={6}>
      <PageHeader title={meta.title} description={meta.description}
        actions={<Button variant="primary" leftIcon="plus" onClick={() => (window.location.hash = `#/${name}/new`)}>Add {meta.one}</Button>} />
      {items === null ? (
        <Spinner label="Loading" />
      ) : items.length === 0 ? (
        <EmptyState icon="plus-circle" title={`No ${meta.title.toLowerCase()} yet`} bordered />
      ) : (
        <ul className="rows" aria-label={meta.title}>
          {items.map((item, index) => (
            <li key={item.id} className="row">
              <div className="row-main">
                <a href={`#/${name}/${item.id}`} className="row-title">{label(name, item) || "(untitled)"}</a>
                <HStack gap={2} wrap>{details(name, item)}</HStack>
              </div>
              <HStack gap={1}>
                {meta.reorder && (
                  <>
                    <IconButton icon="arrow-up" label={`Move ${label(name, item)} up`} variant="ghost" size="sm"
                      disabled={index === 0} onClick={() => void reorder(index, index - 1)} />
                    <IconButton icon="arrow-down" label={`Move ${label(name, item)} down`} variant="ghost" size="sm"
                      disabled={index === items.length - 1} onClick={() => void reorder(index, index + 1)} />
                  </>
                )}
                <IconButton icon="pencil" label={`Edit ${label(name, item)}`} variant="ghost" size="sm"
                  onClick={() => (window.location.hash = `#/${name}/${item.id}`)} />
                <IconButton icon="trash" label={`Delete ${label(name, item)}`} variant="ghost" size="sm"
                  onClick={() => void remove(item)} />
              </HStack>
            </li>
          ))}
        </ul>
      )}
    </VStack>
  );
}

function Editor({ name, id }: { name: CollectionName; id: number | null }) {
  const toast = useToast();
  const meta = META[name];
  const [item, setItem] = useState<Any | null>(id === null ? meta.blank() : null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (id !== null) api.get(name, id).then(setItem, (e) => toast.error(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [name, id]);
  if (!item) return <Spinner label="Loading" />;

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!item) return;
    setBusy(true);
    try {
      const saved = id === null ? await api.create(name, item as never) : await api.replace(name, id, item as never);
      toast.success("Saved");
      if (id === null) window.location.hash = `#/${name}/${saved.id}`;
      else setItem(saved);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  const publicLink = name === "projects" ? `/projects/${(item as Project).slug}`
    : name === "posts" && (item as Post).published ? `/blog/${(item as Post).slug}` : null;
  return (
    <form onSubmit={save}>
      <VStack gap={6}>
        <PageHeader title={id === null ? `New ${meta.one}` : label(name, item) || meta.one}
          back={{ href: `#/${name}`, label: meta.title }}
          actions={
            <HStack gap={2}>
              {publicLink && id !== null && (
                <Button variant="ghost" rightIcon="external-link" onClick={() => window.open(publicLink, "_blank")}>View</Button>
              )}
              <Button type="submit" variant="primary" loading={busy}>Save</Button>
            </HStack>
          } />
        {name === "projects" && <ProjectForm value={item as Project} onChange={setItem} />}
        {name === "experience" && <ExperienceForm value={item as Experience} onChange={setItem} />}
        {name === "skills" && <SkillsForm value={item as SkillGroup} onChange={setItem} />}
        {name === "posts" && <PostForm value={item as Post} onChange={setItem} />}
        <div><Button type="submit" variant="primary" loading={busy}>Save</Button></div>
      </VStack>
    </form>
  );
}

const MD = "Markdown: **bold**, - lists, [links](https://...). Use {{fill: ...}} for anything still to write.";

function ProjectForm({ value, onChange }: { value: Project; onChange: (p: Project) => void }) {
  const set = (change: Partial<Project>) => onChange({ ...value, ...change });
  const [uploads, reload] = useUploads();
  return (
    <>
      <Card title="Basics">
        <VStack gap={4}>
          <Input label="Title" required value={value.title}
            onChange={(e) => set({ title: e.target.value, ...(value.id ? {} : { slug: slugify(e.target.value) }) })} />
          <Input label="Address" hint="Lowercase letters, digits and hyphens: /projects/<this>." required value={value.slug}
            pattern="[a-z0-9]+(-[a-z0-9]+)*" onChange={(e) => set({ slug: e.target.value })} />
          <Select label="Group" value={value.kind}
            options={Object.entries(KIND_LABELS).map(([v, l]) => ({ value: v, label: l }))}
            onChange={(e) => set({ kind: e.target.value as Project["kind"] })} />
          <Switch label="Featured (a card with problem, build and result)" checked={value.featured}
            onChange={(e) => set({ featured: e.target.checked })} />
          <Switch label="Shown on the site" checked={value.visible} onChange={(e) => set({ visible: e.target.checked })} />
          <Textarea label="Summary" hint="One or two sentences." rows={2} autoResize value={value.summary}
            onChange={(e) => set({ summary: e.target.value })} />
          <ListField label="Built with" hint="Comma-separated." commas value={value.tech} onChange={(tech) => set({ tech })} />
        </VStack>
      </Card>
      <Card title="Problem → what I built → result">
        <VStack gap={4}>
          <Textarea label="The problem" hint={MD} rows={4} autoResize value={value.problem} onChange={(e) => set({ problem: e.target.value })} />
          <Textarea label="What I built" hint={MD} rows={6} autoResize value={value.built} onChange={(e) => set({ built: e.target.value })} />
          <Textarea label="The result" hint="Lead with a number." rows={3} autoResize value={value.result} onChange={(e) => set({ result: e.target.value })} />
        </VStack>
      </Card>
      <Card title="Links">
        <VStack gap={4}>
          <Input label="Code" type="url" placeholder="https://github.com/..." value={value.repo_url}
            onChange={(e) => set({ repo_url: e.target.value })} />
          <Switch label="The code is public (link to it)" checked={value.repo_public}
            onChange={(e) => set({ repo_public: e.target.checked })} />
          <Input label="Live site" type="url" placeholder="https://" value={value.live_url}
            onChange={(e) => set({ live_url: e.target.value })} />
        </VStack>
      </Card>
      <Card><ImagesField value={value.images} onChange={(images) => set({ images })} uploads={uploads} reload={reload} /></Card>
    </>
  );
}

function ExperienceForm({ value, onChange }: { value: Experience; onChange: (e: Experience) => void }) {
  const set = (change: Partial<Experience>) => onChange({ ...value, ...change });
  return (
    <Card>
      <VStack gap={4}>
        <Input label="Role" required value={value.role} onChange={(e) => set({ role: e.target.value })} />
        <Input label="Company" required value={value.company} onChange={(e) => set({ company: e.target.value })} />
        <Input label="Location" value={value.location} onChange={(e) => set({ location: e.target.value })} />
        <HStack gap={4} wrap>
          <Input label="Start" type="month" value={value.start} onChange={(e) => set({ start: e.target.value })} />
          <Input label="End" type="month" hint="Empty means present." value={value.end} onChange={(e) => set({ end: e.target.value })} />
        </HStack>
        <Textarea label="Summary" rows={2} autoResize value={value.summary} onChange={(e) => set({ summary: e.target.value })} />
        <ListField label="Wins" hint="One per line. Lead with a measurable result." rows={5} value={value.wins}
          onChange={(wins) => set({ wins })} />
        <ListField label="Tools" hint="Comma-separated." commas value={value.tech} onChange={(tech) => set({ tech })} />
      </VStack>
    </Card>
  );
}

function SkillsForm({ value, onChange }: { value: SkillGroup; onChange: (s: SkillGroup) => void }) {
  return (
    <Card>
      <VStack gap={4}>
        <Input label="Group name" required value={value.name} onChange={(e) => onChange({ ...value, name: e.target.value })} />
        <ListField label="Skills" hint="One per line." rows={8} value={value.skills}
          onChange={(skills) => onChange({ ...value, skills })} />
      </VStack>
    </Card>
  );
}

function PostForm({ value, onChange }: { value: Post; onChange: (p: Post) => void }) {
  const set = (change: Partial<Post>) => onChange({ ...value, ...change });
  return (
    <Card>
      <VStack gap={4}>
        <Input label="Title" required value={value.title}
          onChange={(e) => set({ title: e.target.value, ...(value.id ? {} : { slug: slugify(e.target.value) }) })} />
        <Input label="Address" hint="/blog/<this>" required value={value.slug} pattern="[a-z0-9]+(-[a-z0-9]+)*"
          onChange={(e) => set({ slug: e.target.value })} />
        <Textarea label="Summary" rows={2} autoResize value={value.summary} onChange={(e) => set({ summary: e.target.value })} />
        <Textarea label="Body" hint={MD} rows={16} autoResize value={value.body} onChange={(e) => set({ body: e.target.value })} />
        <Switch label="Published" checked={value.published} onChange={(e) => set({ published: e.target.checked })} />
      </VStack>
    </Card>
  );
}
