import { useRef } from "react";
import Button from "../ui/Button";
import { CloseIcon, MenuIcon, PlusIcon } from "../ui/icons";
import styles from "./FloatingMenu.module.css";

type FloatingMenuProps = {
  apps: { id: string; title: string | null }[];
  activeAppId: string | null;
  userName: string;
  userEmail: string;
  onSelectApp: (id: string) => void;
  onNewApp: () => void;
  onSignOut: () => void;
};

export default function FloatingMenu({
  apps,
  activeAppId,
  userName,
  userEmail,
  onSelectApp,
  onNewApp,
  onSignOut,
}: FloatingMenuProps) {
  // A native modal dialog brings Escape, the focus trap and focus return.
  const dialogRef = useRef<HTMLDialogElement>(null);
  const close = () => dialogRef.current?.close();

  return (
    <>
      <header className={styles.pill}>
        <button type="button" className={styles.pillButton} onClick={onNewApp}>
          <PlusIcon />
          New app
        </button>
        <button
          type="button"
          className={styles.pillButton}
          aria-haspopup="dialog"
          onClick={() => dialogRef.current?.showModal()}
        >
          <MenuIcon />
          Menu
        </button>
      </header>

      <dialog
        ref={dialogRef}
        className={styles.dialog}
        aria-label="Menu"
        onClick={(event) => {
          if (event.target === event.currentTarget) close();
        }}
      >
        <div className={styles.panel}>
          <div className={styles.head}>
            <span className={styles.wordmark}>BuildAI</span>
            <button
              type="button"
              className={styles.close}
              aria-label="Close menu"
              onClick={close}
            >
              <CloseIcon />
            </button>
          </div>

          <nav className={styles.apps} aria-label="Your apps">
            {apps.length === 0 && (
              <p className={styles.empty}>Your apps will appear here.</p>
            )}
            <ol className={styles.list}>
              {apps.map((app) => (
                <li key={app.id} className={styles.item}>
                  <button
                    type="button"
                    className={styles.app}
                    aria-current={app.id === activeAppId ? "true" : undefined}
                    onClick={() => {
                      close();
                      onSelectApp(app.id);
                    }}
                  >
                    {app.title || "New app"}
                  </button>
                </li>
              ))}
            </ol>
          </nav>

          <div className={styles.account}>
            <div className={styles.user}>
              <span>{userName}</span>
              {userName !== userEmail && (
                <span className={styles.email}>{userEmail}</span>
              )}
            </div>
            <Button variant="ghost" size="sm" onClick={onSignOut}>
              Sign out
            </Button>
          </div>
        </div>
      </dialog>
    </>
  );
}
