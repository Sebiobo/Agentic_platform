import { useEffect, type ReactNode } from "react";
import Terminal from "./Terminal";
import TerminalPrompt from "./TerminalPrompt";
import TypedText from "./TypedText";
import { useTypedSteps } from "./useTypedSteps";
import styles from "./TerminalIntro.module.css";

const STATUS_MARKS = { pending: "…", success: "✓", error: "✗" };

export type TerminalStatus = {
  tone: keyof typeof STATUS_MARKS;
  text: string;
};

export type TerminalScript = {
  command: string;
  lines: { mark: string; label?: string; text: string }[];
};

type TerminalIntroProps = {
  script: TerminalScript;
  /** White panel, for use on the dark page. */
  light?: boolean;
  /** Live line under the output; null keeps its space free. */
  status?: TerminalStatus | null;
  /** Actions revealed below the panel once the output has printed. */
  children?: ReactNode;
};

export default function TerminalIntro({
  script,
  light = false,
  status,
  children,
}: TerminalIntroProps) {
  const { command, lines } = script;
  // One step per typed character, then one per line, then the actions.
  const lastStep = command.length + lines.length + 1;
  const { step, finish } = useTypedSteps(command, lastStep);
  const done = step >= lastStep;
  const canSkip = Boolean(children) && !done;

  useEffect(() => {
    if (!canSkip) return;
    window.addEventListener("keydown", finish);
    window.addEventListener("click", finish);
    return () => {
      window.removeEventListener("keydown", finish);
      window.removeEventListener("click", finish);
    };
  }, [canSkip, finish]);

  return (
    <div className={styles.intro}>
      <Terminal title="guest@buildai ~ bash" light={light} className={styles.panel}>
        <p>
          <TerminalPrompt />
          <TypedText text={command} shown={step} />
        </p>

        <ul className={styles.output}>
          {lines.map((line, index) => (
            <li
              key={line.text}
              className={`${styles.line} ${
                step > command.length + index ? "" : styles.pending
              }`}
            >
              <span className={styles.mark} aria-hidden="true">
                {line.mark}
              </span>
              {line.label && <span className={styles.label}>{line.label}</span>}
              <span className={styles.text}>{line.text}</span>
            </li>
          ))}
        </ul>

        {status !== undefined && (
          <p className={`${styles.line} ${styles.status}`} role="status">
            {status && (
              <>
                <span className={styles.mark} aria-hidden="true">
                  {STATUS_MARKS[status.tone]}
                </span>
                <span className={styles.text}>{status.text}</span>
              </>
            )}
          </p>
        )}
      </Terminal>

      {children && (
        <div
          className={`${styles.actions} ${done ? "" : styles.actionsPending}`}
          onFocus={finish}
        >
          {children}
        </div>
      )}
    </div>
  );
}
