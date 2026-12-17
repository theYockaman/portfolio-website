/**
 * Import a LinkedIn data export: choose the zip, see what would change, then import. Fields you edited on the site
 * are kept unless you tick "Replace my edits". The steps to get the zip are in docs/linkedin-import.md.
 */
import { Alert, Badge, Button, Card, Checkbox, HStack, PageHeader, VStack, useToast } from "@theyockaman/ui";
import { useRef, useState } from "react";
import { api, type ImportChange, type ImportResult } from "../api";
import { plural } from "../lib";

const ACTIONS: Record<ImportChange["action"], { label: string; variant: "success" | "primary" | "warning" | "neutral" }> = {
  add: { label: "New", variant: "success" },
  update: { label: "Updated", variant: "primary" },
  conflict: { label: "Your edits kept", variant: "warning" },
  deleted: { label: "You deleted it", variant: "neutral" },
  unchanged: { label: "Unchanged", variant: "neutral" },
};
const ORDER: ImportChange["action"][] = ["add", "update", "conflict", "deleted", "unchanged"];
const NAMES: Record<string, string> = {
  profile: "Profile", experience: "Experience", education: "Education", certifications: "Certification",
  skills: "Skills",
};

function Change({ change, applied }: { change: ImportChange; applied: boolean }) {
  const action = ACTIONS[change.action];
  return (
    <li className="row">
      <div className="row-main">
        <a className="row-title" href={change.link}>{change.title}</a>
        <HStack gap={2} wrap>
          <Badge variant={action.variant}>{action.label}</Badge>
          <span className="muted small">{NAMES[change.collection] ?? change.collection}</span>
          {change.action === "update" && (
            <span className="muted small">{applied ? "Took" : "Takes"} LinkedIn's {change.updated.join(", ")}</span>
          )}
          {change.kept.length > 0 && <span className="muted small">Kept your {change.kept.join(", ")}</span>}
        </HStack>
      </div>
    </li>
  );
}

export function ImportPage() {
  const toast = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [overwrite, setOverwrite] = useState(false);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(chosen: File, apply: boolean, replace = overwrite) {
    setBusy(true);
    try {
      const found = await api.linkedin(chosen, apply, replace);
      setResult(found);
      if (apply) toast.success("Imported");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : String(e));
      if (!apply) setFile(null);
    } finally {
      setBusy(false);
    }
  }

  function choose(chosen: File) {
    setFile(chosen);
    setResult(null);
    void run(chosen, false);
  }

  const counts = result?.counts ?? {};
  const conflicts = counts.conflict ?? 0;
  const work = (counts.add ?? 0) + (counts.update ?? 0) + (overwrite ? conflicts : 0);
  return (
    <VStack gap={6}>
      <PageHeader title="LinkedIn import"
        description="Fill your experience, education, skills and certifications from your LinkedIn data export." />
      <Card title="1. Get your LinkedIn data">
        <VStack gap={2}>
          <p className="muted">
            On LinkedIn: <strong>Settings & Privacy → Data privacy → Get a copy of your data</strong>. Pick Profile,
            Positions, Education, Skills and Certifications, and request the archive. LinkedIn emails you a link to
            a <code>.zip</code>, usually within minutes. Download it and leave it zipped.
          </p>
          <p className="muted small">
            Only your name, headline, summary, area, jobs, schools, skills and certifications are read. Your address,
            birth date, phone and email are not, and the zip isn't kept. Full steps: <code>docs/linkedin-import.md</code>.
          </p>
          <div>
            <Button variant="ghost" rightIcon="external-link"
              onClick={() => window.open("https://www.linkedin.com/mypreferences/d/download-my-data", "_blank", "noopener")}>
              Open LinkedIn's download page
            </Button>
          </div>
        </VStack>
      </Card>
      <Card title="2. Choose the zip">
        <HStack gap={3} align="center" wrap>
          <input ref={input} type="file" accept=".zip,application/zip,application/x-zip-compressed" hidden
            aria-label="LinkedIn export zip"
            onChange={(e) => { const chosen = e.target.files?.[0]; if (chosen) choose(chosen); e.target.value = ""; }} />
          <Button variant={file ? "secondary" : "primary"} leftIcon="upload" loading={busy && !result}
            onClick={() => input.current?.click()}>
            {file ? "Choose another zip" : "Choose zip"}
          </Button>
          {file && <span className="muted small">{file.name}</span>}
        </HStack>
      </Card>
      {result && file && (
        <Card title={result.applied ? "Done" : "3. Check, then import"}>
          <VStack gap={4}>
            <p className="muted">
              {ORDER.filter((a) => counts[a]).map((a) => `${ACTIONS[a].label}: ${counts[a]}`).join(" · ")}
            </p>
            {conflicts > 0 && !result.applied && (
              <Alert variant="warning" title={`You've edited ${plural(conflicts, "item")} since LinkedIn last had them`}>
                Your text stays unless you tick the box below. Everything else still updates.
              </Alert>
            )}
            <ul className="rows" aria-label="Changes">
              {ORDER.flatMap((a) => result.changes.filter((c) => c.action === a)).map((change, index) => (
                <Change key={index} change={change} applied={result.applied} />
              ))}
            </ul>
            {!result.applied && (
              <VStack gap={3}>
                {conflicts > 0 && (
                  <Checkbox label="Replace my edits with LinkedIn's text" checked={overwrite}
                    onChange={(e) => setOverwrite(e.target.checked)} />
                )}
                <div>
                  <Button variant="primary" leftIcon="download" loading={busy} disabled={work === 0}
                    onClick={() => void run(file, true)}>
                    {work === 0 ? "Nothing to import" : `Import ${plural(work, "change")}`}
                  </Button>
                </div>
              </VStack>
            )}
            {result.applied && (
              <p className="muted">
                Polish the wording on each item's page: LinkedIn text is often written for a different reader.
                Import again whenever your LinkedIn changes; your edits are kept.
              </p>
            )}
          </VStack>
        </Card>
      )}
    </VStack>
  );
}
