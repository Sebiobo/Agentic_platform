import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { useLocation } from "react-router-dom";
import FloatingMenu from "../../components/layout/FloatingMenu";
import Button from "../../components/ui/Button";
import Terminal from "../../components/ui/Terminal";
import TerminalLine from "../../components/ui/TerminalLine";
import TerminalPrompt from "../../components/ui/TerminalPrompt";
import TypedText from "../../components/ui/TypedText";
import { useTypedSteps } from "../../components/ui/useTypedSteps";
import { useAuth } from "../../features/auth/useAuth";
import BuildPanel from "../../features/builds/components/BuildPanel";
import PreviewPanel from "../../features/builds/components/PreviewPanel";
import { useBuild } from "../../features/builds/useBuild";
import PromptBox from "../../features/chat/components/PromptBox";
import { useChat } from "../../features/chat/useChat";
import PlanStatus from "../../features/planner/components/PlanStatus";
import ProjectPlanPanel from "../../features/planner/components/ProjectPlanPanel";
import { usePlanner } from "../../features/planner/usePlanner";
import styles from "./PublicPage.module.css";

export default function PublicPage() {
  const { state } = useLocation();
  const { user, logout } = useAuth();
  const {
    conversations,
    activeConversationId,
    selectConversation,
    startNewChat,
    sendMessage,
    messages,
    isLoadingMessages,
    error,
  } = useChat();
  const { project } = usePlanner();
  const { build, lastGoodBuild, canEdit, isEditing, startEdit, startPreview } =
    useBuild();
  const [previewOpen, setPreviewOpen] = useState(false);
  const buildStatusRef = useRef<string | null>(null);
  const threadRef = useRef<HTMLDivElement>(null);
  const sideRef = useRef<HTMLDivElement>(null);

  // Once a good build exists, chat messages are edit instructions: persist
  // the message first, then queue the edit build from it.
  async function handleSendMessage(content: string) {
    const persisted = await sendMessage(content);
    if (persisted && canEdit) await startEdit(content);
  }

  // The preview is local UI state: switching conversation closes it, and a
  // build that transitions to succeeded opens it once (closing it does not
  // reopen it until the status leaves succeeded).
  useEffect(() => {
    setPreviewOpen(false);
    buildStatusRef.current = null;
  }, [activeConversationId]);

  const buildStatus = build?.status ?? null;
  const buildKind = build?.kind;
  useEffect(() => {
    const previous = buildStatusRef.current;
    buildStatusRef.current = buildStatus;
    if (buildStatus !== "succeeded" || previous === "succeeded") return;
    setPreviewOpen(true);
    // A first build the user just watched finish opens by itself. Older apps
    // wait for a click, and BuildProvider restarts previews after edits.
    if (previous !== null && buildKind === "build") void startPreview();
  }, [buildStatus, buildKind, startPreview]);

  // Keep the newest output in view.
  const projectStatus = project?.status;
  const buildPhase = build?.phase;
  useEffect(() => {
    const thread = threadRef.current;
    if (thread) thread.scrollTop = thread.scrollHeight;
  }, [messages.length, projectStatus, buildStatus, buildPhase]);

  const name = user?.name || user?.email || "";
  const greeting = `hello, ${user?.name || "there"}. what are we building?`;
  const greetingSteps = useTypedSteps(greeting, greeting.length);

  const hasActiveConversation = activeConversationId !== null;
  const isNew =
    !hasActiveConversation && messages.length === 0 && !isLoadingMessages;
  const title =
    conversations.find((conversation) => conversation.id === activeConversationId)
      ?.title || "New app";
  const showPreview = previewOpen && lastGoodBuild !== null;
  const side = showPreview ? "preview" : project?.plan ? "plan" : null;

  function showPlan() {
    // On small screens the plan is below the terminal; it must be rendered
    // before it can be scrolled to.
    flushSync(() => setPreviewOpen(false));
    sideRef.current?.scrollIntoView({ block: "start" });
  }

  return (
    <main
      className={`${styles.page} ${showPreview ? styles.dark : ""} ${
        state?.fromSignIn ? styles.arriving : ""
      }`}
    >
      <FloatingMenu
        apps={conversations}
        activeAppId={activeConversationId}
        userName={name}
        userEmail={user?.email ?? ""}
        onSelectApp={(id) => void selectConversation(id)}
        onNewApp={startNewChat}
        onSignOut={logout}
      />

      <div className={`${styles.workspace} ${side ? styles.withSide : ""}`}>
        <div className={styles.terminal}>
          <Terminal
            title={`buildai ~ ${isNew ? "new app" : title}`}
            light={showPreview}
            className={styles.panel}
          >
            <div ref={threadRef} className={styles.thread}>
              {isNew ? (
                <h1 className={styles.greeting}>
                  <TypedText text={greeting} shown={greetingSteps.step} />
                </h1>
              ) : (
                <>
                  <h1 className={styles.srOnly}>{title}</h1>
                  <div
                    className={styles.messages}
                    role="log"
                    aria-label="Conversation"
                  >
                    {isLoadingMessages ? (
                      <TerminalLine tone="working">loading messages</TerminalLine>
                    ) : (
                      messages.map((message) => (
                        <div key={message.id} className={styles.message}>
                          <strong className={styles.srOnly}>
                            {message.role === "user" ? "You" : "BuildAI"}
                          </strong>
                          {message.role === "user" && <TerminalPrompt />}
                          <p className={styles.messageText}>{message.content}</p>
                        </div>
                      ))
                    )}
                  </div>
                </>
              )}

              {hasActiveConversation && (
                <>
                  <PlanStatus />
                  <BuildPanel />
                </>
              )}
              {error && <TerminalLine tone="error">{error}</TerminalLine>}
            </div>

            {lastGoodBuild && (
              <div className={styles.views} role="group" aria-label="Show">
                <Button
                  variant="ghost"
                  size="sm"
                  aria-pressed={!showPreview}
                  onClick={showPlan}
                >
                  Plan
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  aria-pressed={showPreview}
                  onClick={() => setPreviewOpen(true)}
                >
                  My app
                </Button>
              </div>
            )}

            <PromptBox
              onSend={handleSendMessage}
              busy={isEditing}
              placeholder={
                isEditing
                  ? "applying your change…"
                  : canEdit
                    ? "make the header blue…"
                    : hasActiveConversation
                      ? "add more details…"
                      : undefined
              }
            />
          </Terminal>
        </div>

        {side && (
          <div key={side} ref={sideRef} className={styles.side}>
            {side === "preview" ? (
              <PreviewPanel title={title} onClose={() => setPreviewOpen(false)} />
            ) : (
              <ProjectPlanPanel />
            )}
          </div>
        )}
      </div>
    </main>
  );
}
