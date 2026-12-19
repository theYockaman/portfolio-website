/** Form pieces the editors share: list fields, link rows, screenshot rows and the upload picker. */

import { Button, Checkbox, HStack, IconButton, Input, Select, Textarea, VStack, useToast } from "@theyockaman/ui";
import { useEffect, useRef, useState } from "react";
import { api, type Image, type Link, type Upload } from "../api";
import { commaList, lines, move } from "../lib";

/** A list edited as text: one entry per line, or comma-separated. */
export function ListField(props: {
  label: string;
  hint?: string;
  value: string[];
  onChange: (value: string[]) => void;
  commas?: boolean;
  rows?: number;
}) {
  const join = (value: string[]) => value.join(props.commas ? ", " : "\n");
  const [text, setText] = useState(join(props.value));
  const last = useRef(props.value);
  useEffect(() => {
    if (props.value !== last.current) setText(join(props.value));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [props.value]);
  const update = (next: string) => {
    setText(next);
    const parsed = props.commas ? commaList(next) : lines(next);
    last.current = parsed;
    props.onChange(parsed);
  };
  return props.commas ? (
    <Input label={props.label} hint={props.hint} value={text} onChange={(e) => update(e.target.value)} />
  ) : (
    <Textarea label={props.label} hint={props.hint} value={text} rows={props.rows ?? 4} autoResize
      onChange={(e) => update(e.target.value)} />
  );
}

/** Uploads, loaded once per editor. */
export function useUploads(): [Upload[], () => void] {
  const [items, setItems] = useState<Upload[]>([]);
  const load = () => {
    api.uploads().then(setItems, () => setItems([]));
  };
  useEffect(load, []);
  return [items, load];
}

/** Pick an uploaded file, or upload a new one. */
export function UploadPicker(props: {
  label: string;
  hint?: string;
  value: string | null;
  onChange: (name: string | null) => void;
  uploads: Upload[];
  reload: () => void;
  accept: string;
}) {
  const toast = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const wanted = props.accept.split(",").map((type) => type.trim());
  const matching = props.uploads.filter((u) => wanted.some((w) => (w.endsWith("/*") ? u.content_type.startsWith(w.slice(0, -1)) : u.content_type === w)));
  const options = [{ value: "", label: "None yet" }, ...matching.map((u) => ({ value: u.name, label: u.original || u.name }))];
  async function upload(file: File) {
    setBusy(true);
    try {
      const made = await api.upload(file);
      props.reload();
      props.onChange(made.name);
      toast.success(`Uploaded ${file.name}`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <HStack gap={2} align="end" wrap>
      <div style={{ flex: "1 1 16rem" }}>
        <Select label={props.label} hint={props.hint} value={props.value ?? ""} options={options}
          onChange={(e) => props.onChange(e.target.value || null)} />
      </div>
      <input ref={input} type="file" accept={props.accept} hidden
        onChange={(e) => { const file = e.target.files?.[0]; if (file) void upload(file); e.target.value = ""; }} />
      <Button variant="secondary" leftIcon="upload" loading={busy} onClick={() => input.current?.click()}>Upload</Button>
      {props.value && <Button variant="ghost" onClick={() => window.open(`/uploads/${props.value}`, "_blank")}>View</Button>}
    </HStack>
  );
}

/** Label + URL rows: your profiles elsewhere. Each shows on the site as its platform's icon; a ticked one also shows
 * its latest public posts when the platform has a public feed. */
export function LinksField({ value, onChange }: { value: Link[]; onChange: (value: Link[]) => void }) {
  const set = (index: number, change: Partial<Link>) =>
    onChange(value.map((link, i) => (i === index ? { ...link, ...change } : link)));
  return (
    <VStack gap={3}>
      {value.map((link, index) => (
        <div key={index} className="link-row">
          <HStack gap={2} align="end" wrap>
            <div style={{ flex: "0 1 10rem" }}>
              <Input label="Label" placeholder="LinkedIn" value={link.label} onChange={(e) => set(index, { label: e.target.value })} />
            </div>
            <div style={{ flex: "1 1 16rem" }}>
              <Input label="Address" type="url" value={link.url} placeholder="https://"
                onChange={(e) => set(index, { url: e.target.value })} />
            </div>
            <IconButton icon="trash" label={`Remove ${link.label || "link"}`} variant="ghost"
              onClick={() => onChange(value.filter((_, i) => i !== index))} />
          </HStack>
          <HStack gap={4} align="end" wrap>
            <Checkbox label="Show my latest posts" checked={!!link.feed} onChange={(e) => set(index, { feed: e.target.checked })} />
            {link.feed && (
              <div style={{ flex: "1 1 18rem" }}>
                <Input label="Feed address (optional)" type="url" placeholder="https://example.com/rss.xml"
                  hint="Only when the site can't work it out, e.g. a blog on its own domain."
                  value={link.feed_url ?? ""} onChange={(e) => set(index, { feed_url: e.target.value })} />
              </div>
            )}
          </HStack>
        </div>
      ))}
      <div>
        <Button variant="secondary" size="sm" leftIcon="plus"
          onClick={() => onChange([...value, { label: "", url: "", feed: false, feed_url: "" }])}>
          Add profile
        </Button>
      </div>
    </VStack>
  );
}

/** Screenshot rows: an uploaded image (or none, a placeholder) and its description. The first is the cover. */
export function ImagesField(props: { value: Image[]; onChange: (value: Image[]) => void; uploads: Upload[]; reload: () => void }) {
  const { value, onChange } = props;
  const set = (index: number, change: Partial<Image>) =>
    onChange(value.map((image, i) => (i === index ? { ...image, ...change } : image)));
  return (
    <VStack gap={3}>
      <strong>Screenshots</strong>
      <p className="muted">The first one is the cover. Leave the file empty to show a "coming soon" placeholder.</p>
      {value.map((image, index) => (
        <div key={index} className="image-row">
          {image.src ? <img src={`/uploads/${image.src}`} alt="" /> : <div className="image-empty">No file</div>}
          <VStack gap={2} style={{ flex: 1 }}>
            <UploadPicker label={`Screenshot ${index + 1}`} value={image.src || null} uploads={props.uploads} reload={props.reload}
              accept="image/png,image/jpeg,image/webp,image/gif" onChange={(src) => set(index, { src: src ?? "" })} />
            <Input label="Description (alt text)" value={image.alt} onChange={(e) => set(index, { alt: e.target.value })} />
          </VStack>
          <VStack gap={1}>
            <IconButton icon="arrow-up" label="Move up" variant="ghost" disabled={index === 0}
              onClick={() => onChange(move(value, index, index - 1))} />
            <IconButton icon="arrow-down" label="Move down" variant="ghost" disabled={index === value.length - 1}
              onClick={() => onChange(move(value, index, index + 1))} />
            <IconButton icon="trash" label="Remove screenshot" variant="ghost"
              onClick={() => onChange(value.filter((_, i) => i !== index))} />
          </VStack>
        </div>
      ))}
      <div>
        <Button variant="secondary" size="sm" leftIcon="plus" onClick={() => onChange([...value, { src: "", alt: "" }])}>
          Add screenshot
        </Button>
      </div>
    </VStack>
  );
}
