import Button from "../../../components/ui/Button";
import RobotMark from "../../../components/ui/RobotMark";
import {
  CloseIcon,
  ExternalLinkIcon,
  StopIcon,
} from "../../../components/ui/icons";
import { useBuild } from "../useBuild";
import styles from "./PreviewPanel.module.css";

type PreviewPanelProps = {
  open: boolean;
  onClose: () => void;
};

export default function PreviewPanel({ open, onClose }: PreviewPanelProps) {
  const {
    lastGoodBuild,
    isEditing,
    editInstruction,
    preview,
    isLoadingPreview,
    isStartingPreview,
    isStoppingPreview,
    previewError,
    canPreview,
    startPreview,
    stopPreview,
  } = useBuild();

  // Keyed on the last good build so the panel (and the old preview)
  // survives a running or failed edit.
  if (!open || !lastGoodBuild) return null;

  const isRunning = preview?.state === "running" && Boolean(preview.url);
  const isBusy =
    isEditing || isLoadingPreview || isStartingPreview || isStoppingPreview;

  const statusLabel = isEditing
    ? "Applying your edit…"
    : isRunning && preview.url
      ? `Running · ${preview.url}`
      : isStartingPreview
        ? "Starting preview…"
        : isLoadingPreview
          ? "Checking preview status…"
          : previewError
            ? "Preview unavailable"
            : "sandbox · generated app";

  return (
    <section
      className={styles.panel}
      aria-labelledby="preview-heading"
      aria-busy={isBusy}
    >
      <header className={styles.head}>
        <div className={styles.headRow}>
          <h2 id="preview-heading" className={styles.title}>
            Preview
          </h2>
          <button
            type="button"
            className={styles.closeButton}
            onClick={onClose}
            aria-label="Close preview"
          >
            <CloseIcon />
          </button>
        </div>
        <p
          className={styles.status}
          title={isRunning && preview.url ? preview.url : undefined}
        >
          <span
            className={styles.statusDot}
            data-state={
              isRunning
                ? "running"
                : isBusy
                  ? "busy"
                  : previewError
                    ? "error"
                    : "idle"
            }
            aria-hidden="true"
          />
          <span className={styles.statusText}>{statusLabel}</span>
        </p>
        {isRunning && preview.url && (
          <div className={styles.headActions}>
            <a
              className={styles.openLink}
              href={preview.url}
              target="_blank"
              rel="noreferrer"
            >
              <ExternalLinkIcon />
              Open in browser
            </a>
            <Button
              variant="ghost"
              size="sm"
              className={styles.stopButton}
              disabled={isStoppingPreview}
              onClick={() => void stopPreview()}
            >
              <StopIcon />
              {isStoppingPreview ? "Stopping preview…" : "Stop preview"}
            </Button>
          </div>
        )}
      </header>

      {previewError && (
        <div className={styles.alert} role="alert">
          <p className={styles.alertText}>{previewError}</p>
        </div>
      )}

      <div className={styles.body}>
        <div className={styles.phone}>
          <div className={styles.phoneScreen}>
            <div className={styles.phoneBar} aria-hidden="true">
              <span className={styles.notch} />
            </div>
            {isRunning && preview.url ? (
              <>
                <iframe
                  key={preview.image_tag ?? lastGoodBuild.id}
                  src={preview.url}
                  title="Generated app preview"
                  className={styles.frame}
                />
                {isEditing && (
                  <div
                    className={styles.editingOverlay}
                    role="status"
                    aria-live="polite"
                  >
                    <span className={styles.pulse} aria-hidden="true" />
                    <p className={styles.stateText}>
                      Applying your edit
                      {editInstruction ? `: ${editInstruction}` : ""}…
                    </p>
                  </div>
                )}
              </>
            ) : isStartingPreview ? (
              <div className={styles.stateBox} role="status" aria-live="polite">
                <span className={styles.pulse} aria-hidden="true" />
                <p className={styles.stateText}>Starting preview…</p>
              </div>
            ) : isLoadingPreview ? (
              <div className={styles.stateBox} role="status" aria-live="polite">
                <span className={styles.pulse} aria-hidden="true" />
                <p className={styles.stateText}>Checking preview status…</p>
              </div>
            ) : (
              <div className={styles.stateBox}>
                <RobotMark size={56} className={styles.stateRobot} />
                <p className={styles.empty}>
                  Start the generated app in an isolated preview container.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>

      {!isRunning && (
        <div className={styles.footer}>
          <p className={styles.hint}>
            The first start builds the preview image and may take a few
            minutes.
          </p>
          <Button
            className={styles.startButton}
            disabled={!canPreview || isLoadingPreview}
            onClick={() => void startPreview()}
          >
            {isStartingPreview ? "Starting preview…" : "Start preview"}
          </Button>
        </div>
      )}
    </section>
  );
}
