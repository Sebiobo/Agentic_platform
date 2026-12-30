import styles from "./TerminalPrompt.module.css";

export default function TerminalPrompt() {
  return (
    <span className={styles.prompt} aria-hidden="true">
      ~ ${" "}
    </span>
  );
}
