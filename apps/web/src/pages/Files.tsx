/** Files: upload screenshots, the résumé and the photo; copy a file's address; delete what's unused. */
import { Button, Card, DataTable, FileUpload, HStack, IconButton, PageHeader, VStack, useConfirm, useToast } from "@theyockaman/ui";
import { useState } from "react";
import { api, type Upload } from "../api";
import { useUploads } from "../components/fields";
import { bytes } from "../lib";

export function FilesPage() {
  const toast = useToast();
  const confirm = useConfirm();
  const [uploads, reload] = useUploads();
  const [busy, setBusy] = useState(false);

  async function add(files: File[]) {
    setBusy(true);
    for (const file of files) {
      try {
        await api.upload(file);
        toast.success(`Uploaded ${file.name}`);
      } catch (e) {
        toast.error(`${file.name}: ${e instanceof Error ? e.message : String(e)}`);
      }
    }
    setBusy(false);
    reload();
  }

  async function remove(upload: Upload) {
    if (!(await confirm({ title: `Delete ${upload.original || upload.name}?`,
      description: "Pages that use it will show a placeholder instead.", confirmLabel: "Delete", destructive: true }))) return;
    await api.removeUpload(upload.id);
    reload();
  }

  return (
    <VStack gap={6}>
      <PageHeader title="Files" description="PNG, JPEG, WebP or GIF images and PDF files, up to 15 MB each." />
      <Card>
        <FileUpload multiple accept="image/png,image/jpeg,image/webp,image/gif,application/pdf" disabled={busy}
          title="Drop files here or browse" description="Screenshots, your photo, your résumé PDF"
          files={[]} onAdd={(files) => void add(files)} />
      </Card>
      <DataTable<Upload>
        data={uploads}
        rowKey={(u) => String(u.id)}
        searchable
        emptyText="No files yet"
        columns={[
          { key: "preview", header: "", width: 72, render: (u) => u.content_type.startsWith("image/")
            ? <img className="thumb" src={u.url} alt="" /> : <span className="muted small">PDF</span> },
          { key: "original", header: "File", sortable: true, render: (u) => <a href={u.url} target="_blank" rel="noreferrer">{u.original || u.name}</a> },
          { key: "size", header: "Size", align: "right", sortable: true, render: (u) => bytes(u.size) },
          { key: "created_at", header: "Added", sortable: true, render: (u) => u.created_at.slice(0, 10) },
          { key: "actions", header: "", align: "right", render: (u) => (
            <HStack gap={1} justify="end">
              <Button size="sm" variant="ghost" leftIcon="copy"
                onClick={() => { void navigator.clipboard?.writeText(window.location.origin + u.url); toast.success("Address copied"); }}>
                Copy address
              </Button>
              <IconButton icon="trash" label={`Delete ${u.original || u.name}`} variant="ghost" size="sm" onClick={() => void remove(u)} />
            </HStack>
          ) },
        ]}
      />
    </VStack>
  );
}
