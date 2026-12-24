import styles from "./AuthLoading.module.css";

type AuthLoadingProps = {
  compact?: boolean;
};

/** Small shared loading surface for auth checks (full pane or topbar-compact). */
export default function AuthLoading({ compact = false }: AuthLoadingProps) {
  return (
    <div
      className={`${styles.loading} ${compact ? styles.compact : ""}`}
      role="status"
      aria-live="polite"
    >
      <span className={styles.pulse} aria-hidden="true" />
      <span>Loading…</span>
    </div>
  );
}
