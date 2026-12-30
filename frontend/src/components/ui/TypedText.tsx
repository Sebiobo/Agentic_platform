import styles from "./TypedText.module.css";

type TypedTextProps = {
  text: string;
  /** How many characters are visible so far. */
  shown: number;
};

/** Text being typed. The rest is transparent, not absent: it reserves its
    space and screen readers get the whole text instead of each letter. */
export default function TypedText({ text, shown }: TypedTextProps) {
  return (
    <>
      {text.slice(0, shown)}
      <span className={styles.caret} aria-hidden="true" />
      <span className={styles.pending}>{text.slice(shown)}</span>
    </>
  );
}
