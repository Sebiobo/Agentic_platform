import Button from "../../../components/ui/Button";
import TerminalLine from "../../../components/ui/TerminalLine";
import { usePlanner } from "../../planner/usePlanner";
import type { BuildPhase } from "../api";
import { useBuild } from "../useBuild";
import styles from "./BuildPanel.module.css";

const PHASES: { phase: BuildPhase; build: string; edit: string }[] = [
  { phase: "generating", build: "writing your app", edit: "making your change" },
  { phase: "building", build: "putting it together", edit: "putting it together" },
  { phase: "reviewing", build: "checking and fixing", edit: "checking and fixing" },
];

const REPLANNED_STATUSES = [
  "planning",
  "needs_clarification",
  "ready_for_approval",
  "approved",
];

/** Build progress and its next action, as terminal output. */
export default function BuildPanel() {
  const { project } = usePlanner();
  const {
    build,
    isLoadingBuild,
    isStarting,
    isStartingEdit,
    canEdit,
    editError,
    editInstruction,
    buildError,
    canStart,
    canRetry,
    startBuild,
    startEdit,
  } = useBuild();

  if (!project) return null;

  const isEdit = build?.kind === "edit";
  const isActive = build?.status === "queued" || build?.status === "running";
  // An old failure no longer matters once the plan has been reworked.
  const isReplanned =
    !isEdit && !isActive && REPLANNED_STATUSES.includes(project.status);
  const isFailed = build?.status === "failed" && !isReplanned;
  const phaseIndex = PHASES.findIndex(({ phase }) => phase === build?.phase);
  // A rejected edit request has no build of its own, only an instruction.
  const failedEdit = editError
    ? editInstruction
    : isFailed && isEdit
      ? (editInstruction ?? build.edit_instruction)
      : null;

  return (
    <div className={styles.output}>
      <div className={styles.steps} role="status">
        {isActive && phaseIndex === -1 && (
          <TerminalLine tone="working">getting started</TerminalLine>
        )}
        {isActive &&
          PHASES.slice(0, phaseIndex + 1).map((step, index) => (
            <TerminalLine
              key={step.phase}
              tone={index < phaseIndex ? "done" : "working"}
            >
              {isEdit ? step.edit : step.build}
            </TerminalLine>
          ))}
        {isActive && (
          <TerminalLine tone="info">this can take a few minutes</TerminalLine>
        )}
        {build?.status === "succeeded" && !isStartingEdit && (
          <TerminalLine tone="done">
            {isEdit ? "change applied" : "your app is ready"}
          </TerminalLine>
        )}
        {isStartingEdit && (
          <TerminalLine tone="working">getting started</TerminalLine>
        )}
      </div>

      {isFailed && !isStartingEdit && (
        <>
          <TerminalLine tone="error">
            {isEdit
              ? "that change didn't work. your app is still as it was"
              : "something went wrong while building your app"}
          </TerminalLine>
          {build.error_message && (
            <details className={styles.details}>
              <summary>Show details</summary>
              <pre>{build.error_message}</pre>
            </details>
          )}
        </>
      )}
      {buildError && <TerminalLine tone="error">{buildError}</TerminalLine>}
      {editError && <TerminalLine tone="error">{editError}</TerminalLine>}

      {failedEdit && !isActive && (
        <Button
          size="sm"
          disabled={!canEdit}
          onClick={() => void startEdit(failedEdit)}
        >
          Try again
        </Button>
      )}
      {isFailed && !isEdit && (
        <Button
          size="sm"
          disabled={!canRetry}
          onClick={() => void startBuild()}
        >
          {isStarting ? "Starting…" : "Try again"}
        </Button>
      )}
      {project.status === "approved" &&
        !isLoadingBuild &&
        (!build || build.status === "failed") && (
        <Button size="sm" disabled={!canStart} onClick={() => void startBuild()}>
          {isStarting ? "Starting…" : "Build my app"}
        </Button>
      )}
    </div>
  );
}
