import Button from "../../../components/ui/Button";
import { usePlanner } from "../../planner/usePlanner";
import type { BuildPhase, BuildStatus } from "../api";
import { useBuild } from "../useBuild";
import styles from "./BuildPanel.module.css";
import PreviewPanel from "./PreviewPanel";

const STATUS_LABELS: Record<BuildStatus, string> = {
  queued: "Queued",
  running: "Running",
  succeeded: "Succeeded",
  failed: "Failed",
};

const PHASE_LABELS: Record<BuildPhase, string> = {
  generating: "Generating files…",
  building: "Building…",
  reviewing: "Reviewing & repairing…",
};

export default function BuildPanel() {
  const { project } = usePlanner();
  const {
    build,
    isLoadingBuild,
    isStarting,
    buildError,
    canStart,
    canRetry,
    startBuild,
  } = useBuild();

  if (!project) return null;

  const isActive =
    build?.status === "queued" || build?.status === "running";
  const activeLabel = build?.phase
    ? PHASE_LABELS[build.phase]
    : build
      ? STATUS_LABELS[build.status]
      : "";

  return (
    <section
      className={styles.panel}
      aria-labelledby="build-heading"
      aria-busy={isLoadingBuild || isStarting || isActive}
    >
      <header className={styles.header}>
        <div className={styles.titleRow}>
          <h2 id="build-heading" className={styles.title}>
            Build
          </h2>
          {build && (
            <span className={styles.status} data-status={build.status}>
              <span className={styles.statusDot} aria-hidden="true" />
              {STATUS_LABELS[build.status]}
            </span>
          )}
        </div>
        <p className={styles.lede}>
          Runs on the backend after the plan is approved.
        </p>
      </header>

      {buildError && (
        <div className={styles.alert} role="alert">
          <p className={styles.alertText}>{buildError}</p>
        </div>
      )}

      {isLoadingBuild && !build && (
        <div className={styles.statusLine} role="status" aria-live="polite">
          <span className={styles.pulse} aria-hidden="true" />
          <span>Checking build status…</span>
        </div>
      )}

      {build && isActive && (
        <>
          <div className={styles.statusLine} role="status" aria-live="polite">
            <span className={styles.pulse} aria-hidden="true" />
            <span>{activeLabel}</span>
          </div>
          <p className={styles.hint}>
            Attempt {build.attempt}. This can take a few minutes — status
            updates automatically.
          </p>
          <Button fullWidth disabled>
            Build in progress…
          </Button>
        </>
      )}

      {build?.status === "succeeded" && (
        <>
          <div className={styles.successNotice} role="status">
            <span className={styles.successDot} aria-hidden="true" />
            <span>
              Build succeeded (attempt {build.attempt}, build{" "}
              <code className={styles.code}>{build.id.slice(0, 8)}</code>).
              Generated files are on the backend host under{" "}
              <code className={styles.code}>
                workspace/{project.id}/
              </code>
              .
            </span>
          </div>
          <PreviewPanel />
        </>
      )}

      {build?.status === "failed" && (
        <>
          <div className={styles.alert} role="alert">
            <p className={styles.alertTitle}>
              Build failed (attempt {build.attempt})
            </p>
            {build.error_code && (
              <p className={styles.alertText}>
                Error code: <code className={styles.code}>{build.error_code}</code>
              </p>
            )}
            {build.error_message ? (
              <pre className={styles.errorDetail}>{build.error_message}</pre>
            ) : (
              <p className={styles.alertText}>
                The build failed without an error message.
              </p>
            )}
          </div>
          <div className={styles.actions}>
            <Button
              fullWidth
              disabled={!canRetry || isStarting}
              onClick={() => void startBuild()}
            >
              {isStarting ? "Starting build…" : "Retry build"}
            </Button>
            <p className={styles.hint}>
              The approved plan is unchanged — retrying runs a new attempt
              from the same plan.
            </p>
          </div>
        </>
      )}

      {!build && !isLoadingBuild && (
        <>
          {project.status === "approved" ? (
            <div className={styles.actions}>
              <Button
                fullWidth
                disabled={!canStart}
                onClick={() => void startBuild()}
              >
                {isStarting ? "Starting build…" : "Start build"}
              </Button>
              <p className={styles.hint}>
                Generates the app from the approved plan and builds it. This
                can take a few minutes.
              </p>
            </div>
          ) : (
            <p className={styles.empty}>
              Build unlocks after plan approval. Approve the plan above, then
              start the build here.
            </p>
          )}
        </>
      )}
    </section>
  );
}
