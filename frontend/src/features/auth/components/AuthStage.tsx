import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import ButtonLink from "../../../components/ui/ButtonLink";
import TerminalIntro, {
  type TerminalScript,
  type TerminalStatus,
} from "../../../components/ui/TerminalIntro";
import { useAuth } from "../useAuth";
import type { AuthStageContext } from "../useAuthStage";
import AuthLoading from "./AuthLoading";
import styles from "./AuthStage.module.css";

const HOME: TerminalScript = {
  command: "npx buildai start",
  lines: [
    { mark: "✓", label: "describe", text: "tell us about your app" },
    { mark: "✓", label: "plan", text: "review it before anything is built" },
    { mark: "✓", label: "build", text: "we create your app for you" },
    { mark: "✓", label: "preview", text: "open your app in the browser" },
    { mark: "➜", label: "ready", text: "sign in or create an account" },
  ],
};

const SIGN_IN: TerminalScript = {
  command: "buildai login",
  lines: [{ mark: "➜", text: "welcome back, enter your details" }],
};

const SIGN_UP: TerminalScript = {
  command: "buildai signup",
  lines: [{ mark: "➜", text: "let's create your account" }],
};

/** Shared frame for `/`, `/signin` and `/signup`. The terminal stays mounted
    across them (same key in both returns), which is what lets it slide;
    signed-in users at `/` get the page itself. */
export default function AuthStage() {
  const { pathname, key, state } = useLocation();
  const { user, loading } = useAuth();
  const [reported, setReported] = useState<
    (TerminalStatus & { key: string }) | null
  >(null);

  if (pathname === "/") {
    if (loading) return <AuthLoading />;
    if (user) return <Outlet />;
    return (
      <main className={styles.stage}>
        <h1 className={styles.homeTitle}>BuildAI</h1>
        <div key="terminal" className={styles.terminal}>
          <TerminalIntro script={HOME}>
            <ButtonLink to="/signin" variant="ghost">
              Sign in
            </ButtonLink>
            <ButtonLink to="/signup">Sign up</ButtonLink>
          </TerminalIntro>
        </div>
      </main>
    );
  }

  const isSignIn = pathname === "/signin";
  const created: TerminalStatus | null = state?.accountCreated
    ? { tone: "success", text: "account created, now sign in" }
    : null;
  const context: AuthStageContext = {
    // Keyed by visit: a reply that arrives after leaving the page is ignored.
    report: (tone, text) => setReported({ tone, text, key }),
  };

  return (
    <main className={`${styles.stage} ${isSignIn ? styles.signIn : styles.signUp}`}>
      <div key="terminal" className={styles.terminal}>
        <TerminalIntro
          script={isSignIn ? SIGN_IN : SIGN_UP}
          light={isSignIn}
          status={reported?.key === key ? reported : created}
        />
      </div>
      <div
        key={pathname}
        className={styles.pane}
        data-theme={isSignIn ? "dark" : undefined}
      >
        <Outlet context={context} />
      </div>
    </main>
  );
}
