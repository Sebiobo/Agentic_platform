import Button from "../../../components/ui/Button";
import type { ProjectPlan, ProjectStatus } from "../../projects/api";
import { usePlanner } from "../usePlanner";
import styles from "./ProjectPlanPanel.module.css";

const STATUS_LABELS: Record<ProjectStatus, string> = {
  planning: "Planning",
  needs_clarification: "Needs clarification",
  ready_for_approval: "Ready for approval",
  approved: "Approved",
  generating: "Generating",
  preview_ready: "Preview ready",
  failed: "Planning failed",
};

const STACK_LABELS: Record<ProjectPlan["stack"], string> = {
  react_vite_typescript: "React + Vite + TypeScript",
};

export default function ProjectPlanPanel() {
  const {
    project,
    isLoadingProject,
    isGenerating,
    isApproving,
    error,
    approvalError,
    canGenerate,
    canApprove,
    disabledReason,
    generatePlan,
    approvePlan,
    refreshProject,
  } = usePlanner();

  const plan = project?.plan ?? null;
  const mustHave =
    plan?.features.filter((feature) => feature.priority === "must_have") ?? [];
  const niceToHave =
    plan?.features.filter((feature) => feature.priority === "nice_to_have") ??
    [];

  const actionLabel = isGenerating
    ? "Drafting the plan…"
    : plan
      ? "Regenerate plan"
      : "Generate plan";
  const hintId = disabledReason && !isGenerating ? "project-plan-hint" : undefined;

  return (
    <section
      className={styles.panel}
      aria-labelledby="project-plan-heading"
      aria-busy={isGenerating || isApproving}
    >
      <header className={styles.header}>
        <div className={styles.titleRow}>
          <h2 id="project-plan-heading" className={styles.title}>
            Project plan
          </h2>
          {project && (
            <span className={styles.status} data-status={project.status}>
              <span className={styles.statusDot} aria-hidden="true" />
              {STATUS_LABELS[project.status]}
            </span>
          )}
        </div>
        <p className={styles.lede}>
          The construction brief the generator starts from. Generate it
          from this conversation, then adjust the details in the chat.
        </p>
      </header>

      {error && (
        <div className={styles.alert} role="alert">
          <p className={styles.alertText}>{error}</p>
          {!project && !isLoadingProject && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => void refreshProject()}
            >
              Try again
            </Button>
          )}
        </div>
      )}

      {isLoadingProject && (
        <div className={styles.loading} role="status" aria-live="polite">
          <p className={styles.loadingText}>Loading the project plan…</p>
          <div className={styles.skeleton} aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
        </div>
      )}

      {!isLoadingProject && !project && !error && (
        <p className={styles.empty}>
          This conversation is not linked to a project yet.
        </p>
      )}

      {!isLoadingProject && project && (
        <>
          <div className={styles.actions}>
            {plan && project.status === "ready_for_approval" && (
              <>
                <Button
                  fullWidth
                  disabled={!canApprove}
                  onClick={() => void approvePlan()}
                >
                  {isApproving ? "Approving…" : "Approve plan"}
                </Button>
                {isApproving ? (
                  <p
                    className={styles.approvalStatus}
                    role="status"
                    aria-live="polite"
                  >
                    <span className={styles.pulse} aria-hidden="true" />
                    <span>Saving approval…</span>
                  </p>
                ) : (
                  <p className={styles.hint}>
                    Approval locks this plan in as the final brief for construction.
                  </p>
                )}
              </>
            )}

            <Button
              variant={plan ? "ghost" : "primary"}
              fullWidth
              disabled={!canGenerate}
              aria-describedby={hintId}
              onClick={() => void generatePlan()}
            >
              {actionLabel}
            </Button>
            {disabledReason && !isGenerating && (
              <p id="project-plan-hint" className={styles.hint}>
                {disabledReason}
              </p>
            )}
            {approvalError && (
              <div className={styles.alert} role="alert">
                <p className={styles.alertText}>{approvalError}</p>
              </div>
            )}
          </div>

          {plan && project.status === "approved" && (
            <p className={styles.approvedNotice} role="status">
              <span className={styles.approvedDot} aria-hidden="true" />
              <span>Plan approved. This brief is locked in and ready for construction.</span>
            </p>
          )}

          {isGenerating && (
            <div className={styles.generating} role="status" aria-live="polite">
              <span className={styles.pulse} aria-hidden="true" />
              <span>Drafting the plan…</span>
            </div>
          )}

          {isGenerating && !plan && (
            <div className={styles.skeleton} aria-hidden="true">
              <span />
              <span />
              <span />
            </div>
          )}

          {!plan && !isGenerating && (
            <p className={styles.empty}>
              No plan yet. Generate one from this conversation to see the
              summary, features, pages and open questions.
            </p>
          )}

          {plan && (
            <div key={project.updated_at} className={styles.plan}>
              <p className={styles.summary}>{plan.summary}</p>

              <dl className={styles.facts}>
                <div className={styles.fact}>
                  <dt>Target users</dt>
                  <dd>{plan.target_users}</dd>
                </div>
                <div className={styles.fact}>
                  <dt>Technology</dt>
                  <dd>{STACK_LABELS[plan.stack]}</dd>
                </div>
              </dl>

              <section className={styles.section}>
                <h3 className={styles.sectionTitle}>Features</h3>

                {mustHave.length > 0 && (
                  <div className={styles.featureGroup}>
                    <h4 className={styles.groupTitle}>Required</h4>
                    <ul className={styles.featureList}>
                      {mustHave.map((feature, index) => (
                        <li
                          key={`${feature.name}-${index}`}
                          className={styles.feature}
                        >
                          <span className={styles.featureName}>
                            {feature.name}
                          </span>
                          <span className={styles.featureDescription}>
                            {feature.description}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {niceToHave.length > 0 && (
                  <div className={styles.featureGroup}>
                    <h4 className={styles.groupTitle}>Optional</h4>
                    <ul className={styles.featureList}>
                      {niceToHave.map((feature, index) => (
                        <li
                          key={`${feature.name}-${index}`}
                          className={styles.feature}
                        >
                          <span className={styles.featureName}>
                            {feature.name}
                          </span>
                          <span className={styles.featureDescription}>
                            {feature.description}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </section>

              <section className={styles.section}>
                <h3 className={styles.sectionTitle}>Pages</h3>
                <ul className={styles.pageList}>
                  {plan.pages.map((page, index) => (
                    <li key={`${page.name}-${index}`} className={styles.page}>
                      <span className={styles.pageName}>{page.name}</span>
                      <span className={styles.pagePurpose}>{page.purpose}</span>
                      {page.features.length > 0 && (
                        <ul className={styles.pageFeatures}>
                          {page.features.map((feature, featureIndex) => (
                            <li key={`${feature}-${featureIndex}`}>{feature}</li>
                          ))}
                        </ul>
                      )}
                    </li>
                  ))}
                </ul>
              </section>

              <section className={styles.section}>
                <h3 className={styles.sectionTitle}>Design direction</h3>
                <p className={styles.prose}>{plan.design_direction}</p>
              </section>

              {plan.assumptions.length > 0 && (
                <section className={styles.section}>
                  <h3 className={styles.sectionTitle}>Assumptions</h3>
                  <ul className={styles.list}>
                    {plan.assumptions.map((assumption, index) => (
                      <li key={`${assumption}-${index}`}>{assumption}</li>
                    ))}
                  </ul>
                </section>
              )}

              {plan.open_questions.length > 0 && (
                <section className={styles.questions}>
                  <h3 className={styles.questionsTitle}>Needs decisions</h3>
                  <p className={styles.questionsHelp}>
                    Answer them in the chat, then regenerate the plan.
                  </p>
                  <ul className={styles.list}>
                    {plan.open_questions.map((question, index) => (
                      <li key={`${question}-${index}`}>{question}</li>
                    ))}
                  </ul>
                </section>
              )}

              <section className={styles.section}>
                <h3 className={styles.sectionTitle}>Acceptance criteria</h3>
                <ol className={styles.list}>
                  {plan.acceptance_criteria.map((criterion, index) => (
                    <li key={`${criterion}-${index}`}>{criterion}</li>
                  ))}
                </ol>
              </section>
            </div>
          )}
        </>
      )}
    </section>
  );
}
