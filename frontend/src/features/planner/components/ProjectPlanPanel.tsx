import Button from "../../../components/ui/Button";
import { usePlanner } from "../usePlanner";
import styles from "./ProjectPlanPanel.module.css";

const LOCKED_STATUSES = ["approved", "generating", "preview_ready"];

/** The plan as a readable sheet. Progress and errors from drafting it are
    printed in the terminal by PlanStatus. */
export default function ProjectPlanPanel() {
  const {
    project,
    isGenerating,
    isApproving,
    approvalError,
    canGenerate,
    canApprove,
    generatePlan,
    approvePlan,
  } = usePlanner();

  const plan = project?.plan;
  if (!project || !plan) return null;

  const mustHave =
    plan.features.filter((feature) => feature.priority === "must_have");
  const niceToHave =
    plan.features.filter((feature) => feature.priority === "nice_to_have");

  const isLocked = LOCKED_STATUSES.includes(project.status);

  return (
    <section
      className={styles.panel}
      aria-labelledby="project-plan-heading"
      aria-busy={isGenerating || isApproving}
    >
      <div key={project.updated_at} className={styles.plan}>
        <h2 id="project-plan-heading" className={styles.title}>
          Your plan
        </h2>

        {plan.open_questions.length > 0 && (
          <section className={styles.questions}>
            <h3 className={styles.questionsTitle}>Questions for you</h3>
            <p className={styles.questionsHelp}>
              Answer them in the terminal, then update the plan.
            </p>
            <ul className={styles.list}>
              {plan.open_questions.map((question, index) => (
                <li key={`${question}-${index}`}>{question}</li>
              ))}
            </ul>
          </section>
        )}

        <p className={styles.summary}>{plan.summary}</p>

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

        <details className={styles.more}>
          <summary>More details</summary>
          <div className={styles.moreContent}>
            <section className={styles.section}>
              <h3 className={styles.sectionTitle}>Who it is for</h3>
              <p className={styles.prose}>{plan.target_users}</p>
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

            <section className={styles.section}>
              <h3 className={styles.sectionTitle}>What it must do</h3>
              <ol className={styles.list}>
                {plan.acceptance_criteria.map((criterion, index) => (
                  <li key={`${criterion}-${index}`}>{criterion}</li>
                ))}
              </ol>
            </section>
          </div>
        </details>
      </div>

      {!isLocked && (
        <footer className={styles.actions}>
          {approvalError && (
            <p className={styles.error} role="alert">
              {approvalError}
            </p>
          )}
          {project.status === "ready_for_approval" && (
            <Button disabled={!canApprove} onClick={() => void approvePlan()}>
              {isApproving ? "Approving…" : "Approve plan"}
            </Button>
          )}
          <Button
            variant={
              project.status === "ready_for_approval" ? "ghost" : "primary"
            }
            disabled={!canGenerate}
            onClick={() => void generatePlan()}
          >
            {isGenerating ? "Updating…" : "Update plan"}
          </Button>
        </footer>
      )}
    </section>
  );
}
