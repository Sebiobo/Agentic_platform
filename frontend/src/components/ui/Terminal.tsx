import type { ReactNode } from "react";
import styles from "./Terminal.module.css";

type TerminalProps = {
  title: string;
  /** White panel, for use on the dark page. */
  light?: boolean;
  className?: string;
  children: ReactNode;
};

export default function Terminal({
  title,
  light = false,
  className = "",
  children,
}: TerminalProps) {
  return (
    <div
      className={`${styles.panel} ${className}`}
      data-theme={light ? undefined : "dark"}
    >
      <div className={styles.bar} aria-hidden="true">
        <span className={styles.dot} />
        <span className={styles.dot} />
        <span className={styles.dot} />
        <span className={styles.title}>{title}</span>
      </div>
      {children}
    </div>
  );
}
