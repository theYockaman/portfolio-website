/**
 * The first-run setup wizard (`#/setup`; the server's `/setup` redirects here). While no admin exists, the admin
 * opens this instead of sign-in; once setup is done the server refuses any more of it.
 *
 * Steps: the one-time setup code from the server's log, the admin account (with strength and match hints), the
 * site's name and time zone, then one step for each that a feature added (`setup_steps.py`, such as the GitHub
 * username). The server checks each step as you leave it, and everything again when you finish; nothing is kept
 * until then. Finishing signs you in. Sign-up stays off: a portfolio has one admin.
 *
 * After `portfolio setup reset --keep-data` the admin step also offers "Existing data found": take over an old,
 * disabled account (it becomes the admin, so everything it made stays its own) or start fresh.
 */
import { Alert, Card, Checkbox, Input, PasswordInput, RadioGroup, Select, Spinner, Textarea, VStack, Wizard,
  type WizardStep } from "@theyockaman/ui";
import { useEffect, useState } from "react";
import { api, ApiError, type Basics, type SetupField, type SetupInfo, type SetupStep, type StepValues,
  type Takeover, type User } from "../api";
import { blankValues, matchHint, strengthHint, timeZones } from "../lib";

const message = (error: unknown): string => (error instanceof Error ? error.message : String(error));

function browserZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone ?? "";
  } catch {
    return "";
  }
}

/** One field of a feature's step, drawn from its schema. */
function FieldInput({ field, value, error, onChange }: {
  field: SetupField; value: string | boolean | undefined; error?: string;
  onChange: (value: string | boolean) => void;
}) {
  const common = { label: field.label, hint: field.help || undefined, error, name: field.name };
  const text = typeof value === "string" ? value : "";
  switch (field.kind) {
    case "checkbox":
      return <Checkbox label={field.label} name={field.name} checked={value === true}
        onChange={(e) => onChange(e.target.checked)} />;
    case "select":
      return <Select {...common} options={field.options} value={text} onChange={(e) => onChange(e.target.value)} />;
    case "textarea":
      return <Textarea {...common} placeholder={field.placeholder} value={text}
        onChange={(e) => onChange(e.target.value)} />;
    case "password":
      return <PasswordInput {...common} autoComplete="off" value={text} onChange={(e) => onChange(e.target.value)} />;
    default:
      return <Input {...common} type={field.kind === "number" ? "number" : field.kind} placeholder={field.placeholder}
        spellCheck={false} value={text} onChange={(e) => onChange(e.target.value)} />;
  }
}

export function SetupPage({ onDone, onAlreadyDone }: { onDone: (user: User) => void; onAlreadyDone: () => void }) {
  const [info, setInfo] = useState<SetupInfo | null | false>(null);
  useEffect(() => {
    api.setup().then(setInfo, () => setInfo(false));
  }, []);
  useEffect(() => {
    if (info && !info.needed) onAlreadyDone();
  }, [info]);
  if (info === null || (info && !info.needed)) return <div className="center"><Spinner label="Loading" /></div>;
  if (info === false) {
    return (
      <main className="signin">
        <Alert variant="danger">The API didn't answer. Check that it's running, then reload.</Alert>
      </main>
    );
  }
  return <SetupWizard info={info} onDone={onDone} onAlreadyDone={onAlreadyDone} />;
}

function SetupWizard({ info, onDone, onAlreadyDone }: {
  info: SetupInfo; onDone: (user: User) => void; onAlreadyDone: () => void;
}) {
  const min = info.min_password ?? 8;
  const defaults: Basics = info.defaults ?? { app_name: "Portfolio", timezone: "UTC", signup_mode: "off" };
  const zone = browserZone();
  const zones = timeZones(defaults.timezone, zone);
  const added: SetupStep[] = info.steps ?? [];

  const [step, setStep] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [fieldError, setFieldError] = useState<{ field: string | null; text: string } | null>(null);
  // Old accounts the reset disabled (null until the code is checked) and the one to take over (null: start fresh).
  const [options, setOptions] = useState<Takeover[] | null>(null);
  const [takeover, setTakeover] = useState<number | null>(null);
  const [basics, setBasics] = useState<Basics>({
    ...defaults, signup_mode: "off", timezone: zone && zones.includes(zone) ? zone : defaults.timezone,
  });
  const [values, setValues] = useState<Record<string, Record<string, string | boolean>>>(() =>
    Object.fromEntries(added.map((s) => [s.id, Object.fromEntries(
      s.fields.filter((f) => f.default !== null).map((f) => [f.name, f.default as string | boolean]))])));

  const move = (to: number) => {
    setError(null);
    setFieldError(null);
    setStep(to);
  };

  /** The server's answer to a failed request: a wrong code goes back to the first step, a finished setup to
   * sign-in; anything else is the message to show. */
  function failed(failure: unknown): string | false {
    if (failure instanceof ApiError && failure.status === 409) {
      onAlreadyDone();
      return false;
    }
    if (failure instanceof ApiError && failure.status === 403 && step !== 0) {
      setCode("");
      setStep(0);
      setError(failure.message);
      return false;
    }
    return message(failure);
  }

  /** Stay on the step and show `text` above the buttons until something is typed (false: already handled). */
  const stay = (text: string | false): false => {
    if (text) setError(text);
    return false;
  };

  /** Check one step with the server; true moves on. */
  async function check(id: string, sent: StepValues, fields?: string[]): Promise<boolean> {
    try {
      const result = await api.setupCheck(id, code, sent);
      if (result.ok) return true;
      if (result.field && fields?.includes(result.field)) {
        setFieldError({ field: result.field, text: result.message });
        return false;
      }
      return stay(result.message);
    } catch (failure) {
      return stay(failed(failure));
    }
  }

  /** Any edit clears the messages, so an old one never contradicts the live hints. */
  const edited = () => {
    setError(null);
    setFieldError(null);
  };

  /** A feature's step's values, or null when an optional step was left empty (skipped). */
  const stepValues = (s: SetupStep): StepValues | null => {
    const own = values[s.id] ?? {};
    return s.optional && blankValues(own) ? null : own;
  };

  const errorFor = (name: string) => (fieldError?.field === name ? fieldError.text : undefined);
  const match = matchHint(password, confirm);

  const steps: WizardStep[] = [
    {
      label: "Welcome",
      content: (
        <VStack gap={3}>
          <h2 className="setup-heading">Welcome to your portfolio</h2>
          <p>This install has no admin yet. In a few steps you'll make your admin account and name the site.</p>
          <Input label="Setup code" name="code" autoComplete="one-time-code" spellCheck={false} required
            autoCapitalize="characters" placeholder="ABCD-EFGH-JKLM" value={code}
            onChange={(e) => { setCode(e.target.value); edited(); }}
            hint={<>The server printed it when it started, so only someone who can see the server can finish setup.
              Find it with <code>./compose.sh logs api</code> (Windows: <code>.\compose.ps1 logs api</code>), in{" "}
              <code>var/data/setup-code.txt</code>, or with <code>portfolio setup code</code> on the server.</>} />
        </VStack>
      ),
      validate: async () => {
        try {
          const found = await api.setupCode(code.trim());
          if (options === null) {
            // First time through: offer to keep the old admin's data, under its old name.
            setOptions(found);
            setTakeover(found[0]?.id ?? null);
            if (!username && found[0]) setUsername(found[0].username);
          }
          setCode(code.trim());
          return true;
        } catch (failure) {
          return stay(failed(failure));
        }
      },
    },
    {
      label: "Admin account",
      content: (
        <VStack gap={3}>
          <h2 className="setup-heading">Create your admin account</h2>
          <p className="muted">You sign in with this to edit the site. Nobody else can sign up.</p>
          {options && options.length > 0 && (
            <RadioGroup label="Existing data found" name="takeover" error={errorFor("takeover")}
              value={takeover === null ? "fresh" : String(takeover)}
              onChange={(value) => {
                const before = options.find((o) => o.id === takeover);
                const chosen = value === "fresh" ? null : options.find((o) => String(o.id) === value) ?? null;
                setTakeover(chosen?.id ?? null);
                // Follow the choice with the name, unless someone typed their own.
                if (!username.trim() || username.trim() === before?.username) setUsername(chosen?.username ?? "");
                edited();
              }}
              options={[
                ...options.map((o) => ({ value: String(o.id), label: `Take over ${o.username} (${o.role})`,
                  description: `You become this account with the name and password below, and keep everything ${o.username} made.` })),
                { value: "fresh", label: "Start fresh",
                  description: "A new account. The old accounts stay, disabled. Your site's content stays either way." },
              ]} />
          )}
          <Input label="Username" name="username" autoComplete="username" spellCheck={false} required
            value={username} error={errorFor("username")}
            hint="2 to 32 lowercase letters, digits, dots, hyphens or underscores."
            onChange={(e) => { setUsername(e.target.value); edited(); }} />
          <PasswordInput label="Password" name="password" autoComplete="new-password" required minLength={min}
            value={password} error={errorFor("password")} hint={<span aria-live="polite">{strengthHint(password, min)}</span>}
            onChange={(e) => { setPassword(e.target.value); edited(); }} />
          <PasswordInput label="Confirm password" name="confirm" autoComplete="new-password" required value={confirm}
            error={confirm && !match.ok && match.text !== "Keep typing…" ? match.text : undefined}
            success={match.ok ? match.text : undefined}
            hint={match.text === "Keep typing…" ? match.text : undefined}
            onChange={(e) => { setConfirm(e.target.value); edited(); }} />
        </VStack>
      ),
      validate: async () => {
        setFieldError(null);
        const name = username.trim();
        if (password.length < min) {
          setFieldError({ field: "password", text: `Use at least ${min} characters.` });
          return false;
        }
        if (password !== confirm) return stay("The two passwords don't match. Type the same password in both.");
        setUsername(name);
        return check("admin", { username: name, password, takeover }, ["username", "password", "takeover"]);
      },
    },
    {
      label: "Your site",
      content: (
        <VStack gap={3}>
          <h2 className="setup-heading">Your site</h2>
          <Input label="Site name" name="app_name" required maxLength={64} value={basics.app_name}
            hint="Shown in the admin and in emails it sends. Your name and headline go on the Profile page later."
            onChange={(e) => { setBasics({ ...basics, app_name: e.target.value }); edited(); }} />
          <Select label="Time zone" name="timezone" value={basics.timezone}
            hint="For dates in the admin and when scheduled jobs run."
            options={zones.map((tz) => ({ value: tz, label: tz.replace(/_/g, " ") }))}
            onChange={(e) => { setBasics({ ...basics, timezone: e.target.value }); edited(); }} />
        </VStack>
      ),
      validate: () => check("basics", { ...basics, app_name: basics.app_name.trim() }),
    },
    ...added.map((s): WizardStep => ({
      label: s.title,
      optional: s.optional,
      content: (
        <VStack gap={3}>
          <h2 className="setup-heading">{s.title}</h2>
          {s.description && <p className="muted">{s.description}</p>}
          {s.fields.map((field) => (
            <FieldInput key={field.name} field={{ ...field, required: field.required && !s.optional }}
              value={values[s.id]?.[field.name]} error={errorFor(field.name)}
              onChange={(value) => {
                edited();
                setValues({ ...values, [s.id]: { ...values[s.id], [field.name]: value } });
              }} />
          ))}
          {s.optional && <p className="muted small">Optional: leave it empty to skip it.</p>}
        </VStack>
      ),
      validate: () => {
        const sent = stepValues(s);
        return sent === null ? true : check(s.id, sent, s.fields.map((f) => f.name));
      },
    })),
  ];

  async function finish() {
    try {
      const user = await api.setupFinish({
        code,
        admin: { username, password, takeover },
        basics: { ...basics, app_name: basics.app_name.trim(), signup_mode: "off" },
        steps: Object.fromEntries(added.map((s) => [s.id, stepValues(s)])),
      });
      onDone(user);
    } catch (failure) {
      const text = failed(failure);
      if (text) setError(text);
    }
  }

  return (
    <main className="signin setup">
      <Card title={<h1 className="signin-title">Set up your portfolio</h1>}>
        <Wizard steps={steps} step={step} onStepChange={move} onFinish={finish} finishLabel="Finish setup"
          busyLabel="Checking…" error={error ?? undefined} />
      </Card>
    </main>
  );
}
