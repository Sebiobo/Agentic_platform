import type { ReactNode } from "react";
import RobotMark from "../../../components/ui/RobotMark";
import styles from "./AuthLayout.module.css";

type AuthLayoutProps = {
  title: string;
  subtitle: string;
  footer: ReactNode;
  children: ReactNode;
};

export default function AuthLayout({
  title,
  subtitle,
  footer,
  children,
}: AuthLayoutProps) {
  return (
    <main className={styles.page}>
      <aside className={styles.branding}>
        <RobotMark className={styles.robot} size={120} />
        <span className={styles.wordmark}>Agentic Platform</span>
        <h1 className={styles.brandingTitle}>
          Describe the app. The agents build it.
        </h1>
        <p className={styles.brandingText}>
          Planning, architecture, code and testing, with a preview in a sandbox.
        </p>
      </aside>

      <section className={styles.formPane}>
        <div className={styles.inner}>
          <header className={styles.header}>
            <h1>{title}</h1>
            {subtitle && <p>{subtitle}</p>}
          </header>

          {children}

          <footer className={styles.footer}>{footer}</footer>
        </div>
      </section>
    </main>
  );
}
