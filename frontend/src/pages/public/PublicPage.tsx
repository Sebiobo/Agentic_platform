import { useState } from "react";
import Sidebar from "../../components/layout/Sidebar";
import UserMenu from "../../features/auth/components/UserMenu";
import { useAuth } from "../../features/auth/useAuth";
import PromptBox from "../../features/chat/components/PromptBox";
import { useChat } from "../../features/chat/useChat";
import BuildPanel from "../../features/builds/components/BuildPanel";
import ProjectPlanPanel from "../../features/planner/components/ProjectPlanPanel";
import styles from "./PublicPage.module.css";

export default function PublicPage() {
  // Open by default only at plan-rail widths, where the CSS gutter reserves
  // the sidebar's space; below that the overlay would cover the hero.
  const [sidebarOpen, setSidebarOpen] = useState(
    () => window.matchMedia("(min-width: 1181px)").matches,
  );
  const { user } = useAuth();
  const {
    conversations,
    activeConversationId,
    selectConversation,
    startNewChat,
    messages,
    isLoadingMessages,
    error,
  } = useChat();

  const hasMessages = messages.length > 0 || isLoadingMessages;
  const hasActiveConversation = activeConversationId !== null;

  return (
    <div className={styles.layout}>
      <Sidebar
        isOpen={sidebarOpen}
        onToggle={() => setSidebarOpen((open) => !open)}
        profileName={user?.name ?? user?.email ?? "Guest"}
        profileLabel={user ? user.email : "Not signed in"}
        conversations={conversations}
        activeConversationId={activeConversationId}
        onSelectConversation={selectConversation}
        onNewChat={startNewChat}
      />

      <div className={styles.content}>
        <header className={styles.topbar}>
          <UserMenu />
        </header>

        <main
          className={`${styles.main} ${
            hasActiveConversation ? styles.mainActive : ""
          }`}
        >
          <div
            className={`${styles.workspace} ${
              hasActiveConversation ? styles.workspaceActive : ""
            }`}
          >
            <section className={styles.hero}>
              {!hasMessages ? (
                <>
                  <h1
                    className={hasMessages ? styles.srOnly : styles.title}
                  >
                    What are we building today?
                  </h1>
                  <p className={styles.subtitle}>
                    Describe your idea and let's turn it into an app.
                  </p>
                </>
              ) : (
                <div
                  className={styles.messages}
                  role="log"
                  aria-label="Conversation"
                >
                  {isLoadingMessages ? (
                    <p className={styles.subtitle} role="status">
                      Loading messages...
                    </p>
                  ) : (
                    messages.map((msg) => (
                      <div
                        key={msg.id}
                        className={`${styles.message} ${
                          msg.role === "user"
                            ? styles.messageUser
                            : styles.messageAssistant
                        }`}
                      >
                        <strong className={styles.messageRole}>
                          {msg.role === "user" ? "You" : "Assistant"}
                        </strong>
                        <p className={styles.messageContent}>{msg.content}</p>
                      </div>
                    ))
                  )}
                </div>
              )}

              {error && (
                <p className={styles.error} role="alert">
                  {error}
                </p>
              )}

              <PromptBox />
            </section>

            {hasActiveConversation && (
              <div className={styles.planRail}>
                <ProjectPlanPanel />
                <BuildPanel />
              </div>
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
