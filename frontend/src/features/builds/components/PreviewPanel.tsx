import Button from "../../../components/ui/Button";
import { useBuild } from "../useBuild";
import styles from "./PreviewPanel.module.css";

export default function PreviewPanel() {
  const {
    build,
    preview,
    isLoadingPreview,
    isStartingPreview,
    isStoppingPreview,
    previewError,
    canPreview,
    startPreview,
    stopPreview,
  } = useBuild();

  if (build?.status !== "succeeded") return null;

  const isRunning = preview?.state === "running" && Boolean(preview.url);
  const isBusy = isLoadingPreview || isStartingPreview || isStoppingPreview;

  return (
    <section
      className={styles.panel}
      aria-labelledby="preview-heading"
      aria-busy={isBusy}
    >
      <header className={styles.header}>
        <div className={styles.titleRow}>
          <h2 id="preview-heading" className={styles.title}>
            Preview
          </h2>
          {preview?.state === "running" && (
            <span className={styles.status} data-status="running">
              <span className={styles.statusDot} aria-hidden="true" />
              Running
            </span>
          )}
        </div>
      </header>

      {previewError && (
        <div className={styles.alert} role="alert">
          <p className={styles.alertText}>{previewError}</p>
        </div>
      )}

      {isStartingPreview && (
        <div className={styles.statusLine} role="status" aria-live="polite">
          <span className={styles.pulse} aria-hidden="true" />
          <span>Starting preview…</span>
        </div>
      )}

      {isLoadingPreview && !isStartingPreview && (
        <div className={styles.statusLine} role="status" aria-live="polite">
          <span>Checking preview status…</span>
        </div>
      )}

      {isRunning && preview.url ? (
        <>
          <iframe
            src={preview.url}
            title="Generated app preview"
            className={styles.frame}
          />
          <div className={styles.actionsRow}>
            <a
              className={styles.openLink}
              href={preview.url}
              target="_blank"
              rel="noreferrer"
            >
              Open in new tab
            </a>
            <Button
              variant="ghost"
              disabled={isStoppingPreview}
              onClick={() => void stopPreview()}
            >
              {isStoppingPreview ? "Stopping preview…" : "Stop preview"}
            </Button>
          </div>
        </>
      ) : (
        <>
          <p className={styles.empty}>
            Run the generated app in an isolated preview container.
          </p>
          <div className={styles.actions}>
            <Button
              fullWidth
              disabled={!canPreview || isLoadingPreview}
              onClick={() => void startPreview()}
            >
              {isStartingPreview ? "Starting preview…" : "Start preview"}
            </Button>
            <p className={styles.hint}>
              The first start builds the preview image and can take a few
              minutes.
            </p>
          </div>
        </>
      )}
    </section>
  );
}
