import type { ReactNode } from "react";
import styles from "./TerminalLine.module.css";

const MARKS = { info: "➜", working: "…", done: "✓", error: "✗" };

type TerminalLineProps = {
  tone: keyof typeof MARKS;
  children: ReactNode;
};

/** One line of terminal output. */
export default function TerminalLine({ tone, children }: TerminalLineProps) {
  return (
    <p
      className={styles.line}
      data-tone={tone}
      role={tone === "error" ? "alert" : undefined}
    >
      <span className={styles.mark} aria-hidden="true">
        {MARKS[tone]}
      </span>
      <span className={styles.text}>{children}</span>
    </p>
  );
}
