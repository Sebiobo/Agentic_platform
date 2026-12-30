import Button from "../../../components/ui/Button";
import TerminalLine from "../../../components/ui/TerminalLine";
import type { ProjectStatus } from "../../projects/api";
import { usePlanner } from "../usePlanner";
import styles from "./PlanStatus.module.css";

const PLAN_LINES: Record<ProjectStatus, string> = {
  planning: "plan drafted",
  needs_clarification: "plan drafted, with a few questions for you",
  ready_for_approval: "plan ready, take a look and approve it",
  approved: "plan approved",
  generating: "plan approved",
  preview_ready: "plan approved",
  failed: "plan ready",
};

/** Planning progress, as terminal output. The plan itself is in
    ProjectPlanPanel. */
export default function PlanStatus() {
  const {
    project,
    isLoadingProject,
    isGenerating,
    error,
    canGenerate,
    disabledReason,
    generatePlan,
    refreshProject,
  } = usePlanner();

  return (
    <div className={styles.output}>
      <div role="status">
        {!project && isLoadingProject && (
          <TerminalLine tone="working">loading your app</TerminalLine>
        )}
        {isGenerating && (
          <TerminalLine tone="working">drafting your plan</TerminalLine>
        )}
        {project?.plan && !isGenerating && (
          <TerminalLine tone="done">{PLAN_LINES[project.status]}</TerminalLine>
        )}
      </div>

      {error && <TerminalLine tone="error">{error}</TerminalLine>}
      {error && !project && !isLoadingProject && (
        <Button size="sm" onClick={() => void refreshProject()}>
          Try again
        </Button>
      )}

      {project && !project.plan && !isGenerating && (
        <>
          <TerminalLine tone="info">
            add more details, or create the plan when you are ready
          </TerminalLine>
          <Button
            size="sm"
            disabled={!canGenerate}
            title={disabledReason ?? undefined}
            onClick={() => void generatePlan()}
          >
            Create the plan
          </Button>
        </>
      )}
    </div>
  );
}
