import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { MenuIcon, PlusIcon } from "../ui/icons";
import styles from "./Sidebar.module.css";

export type SidebarConversation = {
  id: string;
  title: string | null;
};

type SidebarProps = {
  isOpen: boolean;
  onToggle: () => void;
  profileName: string;
  profileLabel: string;
  conversations: SidebarConversation[];
  activeConversationId: string | null;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
};

export default function Sidebar({
  isOpen,
  onToggle,
  profileName,
  profileLabel,
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewChat,
}: SidebarProps) {
  const openButtonRef = useRef<HTMLButtonElement>(null);
  const wasOpenRef = useRef(isOpen);

  // Esc closes the drawer; focus returns to the toggle that reopens it.
  useEffect(() => {
    if (!isOpen) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onToggle();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, onToggle]);

  useEffect(() => {
    if (wasOpenRef.current && !isOpen) openButtonRef.current?.focus();
    wasOpenRef.current = isOpen;
  }, [isOpen]);

  return (
    <>
      {!isOpen && (
        <button
          ref={openButtonRef}
          type="button"
          className={styles.openButton}
          onClick={onToggle}
          aria-label="Open sidebar"
          aria-expanded={isOpen}
        >
          <MenuIcon />
        </button>
      )}

      <div
        className={`${styles.backdrop} ${isOpen ? styles.backdropVisible : ""}`}
        onClick={onToggle}
        aria-hidden="true"
      />

      <aside
        className={`${styles.sidebar} ${isOpen ? styles.open : ""}`}
        aria-label="Sidebar"
        inert={!isOpen}
      >
        <div className={styles.header}>
          <Link to="/" className={styles.logo} onClick={onNewChat}>
            Agentic Platform
          </Link>

          <button
            type="button"
            className={styles.iconButton}
            onClick={onToggle}
            aria-label="Close sidebar"
            aria-expanded={isOpen}
          >
            <MenuIcon />
          </button>
        </div>

        <nav className={styles.navigation}>
          <Link
            to="/"
            className={`${styles.navLink} ${styles.newChat}`}
            onClick={onNewChat}
          >
            <PlusIcon />
            New conversation
          </Link>
        </nav>

        {conversations.length > 0 && (
          <div className={styles.history}>
            <span className={styles.sectionTitle}>Saved</span>
            {conversations.map((conv) => (
              <button
                key={conv.id}
                type="button"
                aria-current={
                  conv.id === activeConversationId ? "true" : undefined
                }
                className={`${styles.navLink} ${
                  conv.id === activeConversationId ? styles.active : ""
                }`}
                onClick={() => onSelectConversation(conv.id)}
              >
                <span className={styles.profileName}>
                  {conv.title || "New conversation"}
                </span>
              </button>
            ))}
          </div>
        )}

        <div className={styles.profile}>
          <div className={styles.avatar}>
            {profileName.charAt(0).toUpperCase()}
          </div>

          <div className={styles.profileInfo}>
            <span className={styles.profileName}>{profileName}</span>
            <span className={styles.profileLabel}>{profileLabel}</span>
          </div>
        </div>
      </aside>
    </>
  );
}