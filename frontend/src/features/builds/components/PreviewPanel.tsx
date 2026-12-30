import { useState } from "react";
import Button from "../../../components/ui/Button";
import {
  CloseIcon,
  ExternalLinkIcon,
  PhoneIcon,
  StopIcon,
} from "../../../components/ui/icons";
import { useBuild } from "../useBuild";
import styles from "./PreviewPanel.module.css";

type PreviewPanelProps = {
  title: string;
  onClose: () => void;
};

/** The generated app in a browser window. */
export default function PreviewPanel({ title, onClose }: PreviewPanelProps) {
  const [phoneWidth, setPhoneWidth] = useState(false);
  const {
    lastGoodBuild,
    isEditing,
    preview,
    isLoadingPreview,
    isStartingPreview,
    isStoppingPreview,
    previewError,
    canPreview,
    startPreview,
    stopPreview,
  } = useBuild();

  // Keyed on the last good build so the window (and the old preview)
  // survives a running or failed edit.
  if (!lastGoodBuild) return null;

  const url = preview?.state === "running" ? preview.url : null;
  const isWaiting = isStartingPreview || isLoadingPreview;

  return (
    <section className={styles.window} aria-label="Your app" aria-busy={isWaiting}>
      <header className={styles.bar}>
        <span className={styles.address}>{title}</span>
        {url && (
          <>
            <button
              type="button"
              className={`${styles.tool} ${styles.phoneToggle}`}
              aria-label="Phone width"
              title="Phone width"
              aria-pressed={phoneWidth}
              onClick={() => setPhoneWidth((current) => !current)}
            >
              <PhoneIcon />
            </button>
            <a
              className={styles.tool}
              href={url}
              target="_blank"
              rel="noreferrer"
              aria-label="Open in a new tab"
              title="Open in a new tab"
            >
              <ExternalLinkIcon />
            </a>
            <button
              type="button"
              className={styles.tool}
              aria-label="Stop preview"
              title="Stop preview"
              disabled={isStoppingPreview}
              onClick={() => void stopPreview()}
            >
              <StopIcon />
            </button>
          </>
        )}
        <button
          type="button"
          className={styles.tool}
          aria-label="Close preview"
          title="Close preview"
          onClick={onClose}
        >
          <CloseIcon />
        </button>
      </header>

      {previewError && (
        <p className={styles.error} role="alert">
          {previewError}
        </p>
      )}

      <div className={styles.body}>
        {url ? (
          <iframe
            key={preview?.image_tag ?? lastGoodBuild.id}
            src={url}
            title="Your app"
            className={`${styles.frame} ${phoneWidth ? styles.framePhone : ""}`}
          />
        ) : (
          <div className={styles.empty} role="status">
            <p>{isWaiting ? "Opening your app…" : "Your app is ready."}</p>
            {!isWaiting && (
              <Button disabled={!canPreview} onClick={() => void startPreview()}>
                Open my app
              </Button>
            )}
          </div>
        )}
        {url && isEditing && (
          <p className={styles.updating} role="status">
            Applying your change…
          </p>
        )}
      </div>
    </section>
  );
}
