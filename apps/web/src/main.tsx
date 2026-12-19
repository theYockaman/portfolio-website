/**
 * The portfolio's admin, served at /admin/. Sign in, then edit everything the public site shows. Pages are picked by
 * the address's #hash (#/projects/3), so reloading keeps your place and no router is needed.
 */
import "@theyockaman/ui/tokens.css";
import "@theyockaman/ui/style.css";
import "./styles.css";

import { AppShell, Button, ConfirmProvider, HStack, IconButton, Sidebar, Spinner, ToastProvider } from "@theyockaman/ui";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, onSignedOut, type User } from "./api";
import { route } from "./lib";
import { AccountPage } from "./pages/Account";
import { CollectionPage } from "./pages/Collections";
import { FilesPage } from "./pages/Files";
import { GitHubPage } from "./pages/GitHub";
import { SocialPage } from "./pages/Social";
import { ImportPage } from "./pages/Import";
import { MessagesPage } from "./pages/Messages";
import { OverviewPage } from "./pages/Overview";
import { ProfilePage } from "./pages/Profile";
import { SetupPage } from "./pages/Setup";
import { SignInPage } from "./pages/SignIn";

function useHash(): string[] {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const changed = () => setHash(window.location.hash);
    window.addEventListener("hashchange", changed);
    return () => window.removeEventListener("hashchange", changed);
  }, []);
  return route(hash);
}

function useTheme(): [string, () => void] {
  const initial = document.documentElement.dataset.theme
    ?? (window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  const [theme, setTheme] = useState(initial);
  const toggle = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("theme", next);
    } catch {
      // private mode: the choice lasts until reload
    }
    setTheme(next);
  };
  return [theme, toggle];
}

function Page({ parts, unread, refreshUnread }: { parts: string[]; unread: number; refreshUnread: () => void }) {
  const [section, id] = parts;
  switch (section) {
    case "profile":
      return <ProfilePage />;
    case "projects":
    case "experience":
    case "education":
    case "certifications":
    case "skills":
    case "media":
    case "posts":
      return <CollectionPage name={section} id={id} />;
    case "import":
      return <ImportPage />;
    case "github":
      return <GitHubPage />;
    case "social":
      return <SocialPage />;
    case "files":
      return <FilesPage />;
    case "messages":
      return <MessagesPage onChange={refreshUnread} />;
    case "account":
      return <AccountPage />;
    default:
      return <OverviewPage unread={unread} />;
  }
}

function Admin({ user, onSignOut }: { user: User; onSignOut: () => void }) {
  const parts = useHash();
  const [theme, toggleTheme] = useTheme();
  const [menuOpen, setMenuOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const refreshUnread = () => {
    api.contactStatus().then((s) => setUnread(s.unread), () => undefined);
  };
  useEffect(refreshUnread, []);
  useEffect(() => setMenuOpen(false), [parts.join("/")]);
  const current = parts[0] ?? "";
  const item = (label: string, href: string, icon: Parameters<typeof Sidebar>[0]["sections"][0]["items"][0]["icon"], count?: number) => ({
    label, icon, href: `#/${href}`, active: current === href, count: count || undefined,
  });
  const sidebar = (
    <Sidebar aria-label="Admin"
      header={<a className="brand" href="#/">Portfolio admin</a>}
      sections={[
        { items: [item("Overview", "", "home")] },
        { title: "Content", items: [item("Profile", "profile", "user"), item("Projects", "projects", "briefcase"),
          item("Experience", "experience", "history"), item("Education", "education", "graduation-cap"),
          item("Certifications", "certifications", "award"), item("Skills", "skills", "list-checks"),
          item("Media", "media", "video"), item("Posts", "posts", "file-text"), item("Files", "files", "folder")] },
        { title: "Connected", items: [item("LinkedIn import", "import", "upload"), item("GitHub", "github", "github"), item("Social", "social", "share")] },
        { title: "Inbox", items: [item("Messages", "messages", "inbox", unread)] },
        { title: "You", items: [item("Account", "account", "key")] },
      ]}
      footer={<p className="muted small">Signed in as {user.username}</p>}
    />
  );
  const header = (
    <HStack gap={2} justify="space-between" className="topbar">
      <IconButton className="menu-button" icon="menu" label="Menu" variant="ghost" onClick={() => setMenuOpen(true)} />
      <HStack gap={2}>
        <Button variant="ghost" rightIcon="external-link" onClick={() => window.open("/", "_blank")}>View site</Button>
        <IconButton icon={theme === "dark" ? "sun" : "moon"} variant="ghost" tooltip
          label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"} onClick={toggleTheme} />
        <Button variant="secondary" leftIcon="log-out" onClick={onSignOut}>Sign out</Button>
      </HStack>
    </HStack>
  );
  return (
    <AppShell header={header} sidebar={sidebar} mobileSidebarOpen={menuOpen} onMobileSidebarClose={() => setMenuOpen(false)}>
      <main className="page">
        <Page parts={parts} unread={unread} refreshUnread={refreshUnread} />
      </main>
    </AppShell>
  );
}

function App() {
  // undefined while checking, null when signed out.
  const [user, setUser] = useState<User | null | undefined>(undefined);
  // Whether the setup wizard is open (no admin yet); undefined while checking.
  const [setup, setSetup] = useState<boolean | undefined>(undefined);
  const parts = useHash();
  useEffect(() => {
    api.me().then(setUser, () => setUser(null));
    api.status().then((s) => setSetup(s.setup), () => setSetup(false));
    return onSignedOut(() => setUser(null));
  }, []);
  if (user === undefined || (user === null && setup === undefined)) {
    return <div className="center"><Spinner label="Loading" /></div>;
  }
  if (user === null && (setup || parts[0] === "setup")) {
    const leave = () => {
      setSetup(false);
      window.location.hash = "#/";
    };
    return <SetupPage onAlreadyDone={leave} onDone={(admin) => {
      leave();
      setUser(admin);
    }} />;
  }
  if (user === null) {
    return <SignInPage onSignedIn={setUser} />;
  }
  const signOut = () => {
    api.logout().finally(() => setUser(null));
  };
  return <Admin user={user} onSignOut={signOut} />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ToastProvider>
      <ConfirmProvider>
        <App />
      </ConfirmProvider>
    </ToastProvider>
  </StrictMode>,
);
