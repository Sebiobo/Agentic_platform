import { useEffect, useRef, useState } from "react";
import Sidebar from "../../components/layout/Sidebar";
import Button from "../../components/ui/Button";
import ButtonLink from "../../components/ui/ButtonLink";
import ConstructionIllustration from "../../components/ui/ConstructionIllustration";
import RobotMark from "../../components/ui/RobotMark";
import UserMenu from "../../features/auth/components/UserMenu";
import { useAuth } from "../../features/auth/useAuth";
import PromptBox from "../../features/chat/components/PromptBox";
import { useChat } from "../../features/chat/useChat";
import BuildPanel from "../../features/builds/components/BuildPanel";
import PreviewPanel from "../../features/builds/components/PreviewPanel";
import { useBuild } from "../../features/builds/useBuild";
import ProjectPlanPanel from "../../features/planner/components/ProjectPlanPanel";
import { usePlanner } from "../../features/planner/usePlanner";
import styles from "./PublicPage.module.css";

const SPEECH_LINES = [
  "The site is clear. Press the button and I'll lay the first piece.",
  "Authentication is in. Moving on!",
  "We have accounts and data. The API is next.",
  "The API is solid. Now the interface.",
  "Looking good! Tests are all that's left.",
  "Done! The building passed inspection.",
];

const AGENTS = [
  {
    name: "Planner",
    alias: "the surveyor",
    description: "Measures the site: turns the request into steps.",
  },
  {
    name: "Architect",
    alias: "the crane operator",
    description: "Raises the structure: files and data model.",
  },
  {
    name: "Programmer",
    alias: "the robot builder",
    description: "Lays the bricks: writes the components.",
  },
  {
    name: "Tester",
    alias: "the inspector",
    description: "Does the inspection: runs and checks the app.",
  },
];

type AgentStepState = "done" | "working" | "waiting" | "failed";

const STEP_STATUS_LABELS: Record<AgentStepState, string> = {
  done: "✓ Done",
  working: "● Working",
  waiting: "Waiting",
  failed: "Failed",
};

export default function PublicPage() {
  // Open by default only at desktop widths, where the CSS gutter reserves
  // the sidebar's space; below that the overlay would cover the hero.
  const [sidebarOpen, setSidebarOpen] = useState(
    () => window.matchMedia("(min-width: 1181px)").matches,
  );
  const [floorCount, setFloorCount] = useState(2);
  const { user } = useAuth();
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
  const { build, lastGoodBuild, canEdit, isEditing, startEdit } = useBuild();

  // Once a good build exists, chat messages are edit instructions: persist
  // the message first, then queue the edit build from it.
  async function handleSendMessage(content: string) {
    if (canEdit) {
      const persisted = await sendMessage(content);
      if (persisted) {
        await startEdit(content);
      }
      return;
    }
    await sendMessage(content);
  }
  const [previewOpen, setPreviewOpen] = useState(false);
  const buildStatusRef = useRef<string | null>(null);

  // The preview panel is local UI state: switching conversation closes it,
  // and a build that transitions to succeeded opens it once (closing it
  // does not reopen it until the status leaves succeeded).
  useEffect(() => {
    setPreviewOpen(false);
    buildStatusRef.current = null;
  }, [activeConversationId]);

  useEffect(() => {
    const succeeded = build?.status === "succeeded";
    if (succeeded && buildStatusRef.current !== "succeeded") {
      setPreviewOpen(true);
    }
    buildStatusRef.current = build?.status ?? null;
  }, [build?.status]);

  const hasMessages = messages.length > 0 || isLoadingMessages;
  const hasActiveConversation = activeConversationId !== null;
  const isLanding = !user && !hasMessages;
  const activeTitle =
    conversations.find((conversation) => conversation.id === activeConversationId)
      ?.title || "New app";

  // Action-row buttons mirror the panels' own render conditions, so they
  // never point at a card that is not in the thread: the plan card needs a
  // project, the build card renders only with a project, and the preview
  // panel renders only after a successful build.
  const showPlanAction = Boolean(project);
  const showBuildAction = Boolean(project);
  const showPreviewAction = Boolean(lastGoodBuild);
  const showActionRow =
    hasActiveConversation &&
    (showPlanAction || showBuildAction || showPreviewAction);

  const plannerState: AgentStepState =
    project?.status === "failed"
      ? "failed"
      : project &&
          ["ready_for_approval", "approved", "generating", "preview_ready"].includes(
            project.status,
          )
        ? "done"
        : project?.status === "planning"
          ? "working"
          : "waiting";
  const architectState: AgentStepState = build ? "done" : "waiting";
  const programmerState: AgentStepState =
    build?.status === "succeeded"
      ? "done"
      : build?.status === "failed"
        ? "failed"
        : build?.status === "running" &&
            (build.phase === "generating" || build.phase === "building")
          ? "working"
          : "waiting";
  const testerState: AgentStepState =
    build?.status === "succeeded"
      ? "done"
      : build?.status === "failed" && build.phase === "reviewing"
        ? "failed"
        : build?.status === "running" && build.phase === "reviewing"
          ? "working"
          : "waiting";

  const agentSteps: {
    name: string;
    sub: string;
    state: AgentStepState;
  }[] = [
    { name: "Planner", sub: "The surveyor: requirements and steps", state: plannerState },
    { name: "Architect", sub: "The crane operator: structure and data", state: architectState },
    { name: "Programmer", sub: "The robot: React components", state: programmerState },
    { name: "Tester", sub: "The inspector: runs and checks", state: testerState },
  ];

  function handleBuildFloor() {
    setFloorCount((current) => (current >= 5 ? 0 : current + 1));
  }

  function scrollToCard(cardId: string) {
    // No explicit behavior: the thread's CSS scroll-behavior decides
    // (smooth normally, auto under reduced motion).
    document.getElementById(cardId)?.scrollIntoView({ block: "start" });
  }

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

      <div
        className={`${styles.content} ${
          isLanding ? styles.contentLanding : ""
        } ${
          !isLanding && !hasActiveConversation ? styles.contentChat : ""
        } ${
          !isLanding && hasActiveConversation ? styles.contentActive : ""
        }`}
      >
        <header
          className={`${styles.topbar} ${
            isLanding || hasActiveConversation ? styles.topbarSplit : ""
          } ${isLanding ? styles.topbarLanding : ""}`}
        >
          {isLanding && <span className={styles.wordmark}>Agentic Platform</span>}
          {hasActiveConversation && !isLanding && (
            <div className={styles.topbarLeft}>
              <span className={styles.activeTitle}>{activeTitle}</span>
            </div>
          )}
          <UserMenu />
        </header>

        {isLanding ? (
          <main className={`${styles.main} ${styles.mainLanding}`}>
            <div className={styles.landing}>
              <section className={styles.landingHero}>
                <h1 className={styles.landingTitle}>
                  Your app, built piece by piece.
                </h1>
                <p className={styles.landingSub}>
                  Describe what you need. The team of agents draws up the plan,
                  raises the structure, writes the code and verifies it.
                </p>
                <div className={styles.landingActions}>
                  <Button className={styles.landingButton} onClick={handleBuildFloor}>
                    {floorCount >= 5 ? "Demolish and restart" : "Build a floor"}
                  </Button>
                  <ButtonLink
                    to="/signin"
                    variant="ghost"
                    className={styles.landingButton}
                  >
                    Start a project
                  </ButtonLink>
                </div>
                <p className={styles.speech} aria-live="polite">
                  <strong className={styles.speechWho}>Robo:</strong>{" "}
                  {SPEECH_LINES[floorCount]}
                </p>
              </section>

              <div className={styles.illustrationCard}>
                <ConstructionIllustration floorCount={floorCount} />
              </div>

              <ul className={styles.agentCards}>
                {AGENTS.map((agent) => (
                  <li key={agent.name} className={styles.agentCard}>
                    <strong className={styles.agentName}>{agent.name}</strong>
                    <span className={styles.agentAlias}>{agent.alias}</span>
                    <p className={styles.agentDesc}>{agent.description}</p>
                  </li>
                ))}
              </ul>
            </div>
          </main>
        ) : (
          <main
            className={`${styles.main} ${
              hasActiveConversation ? styles.mainActive : styles.mainChat
            }`}
          >
            <div
              className={`${styles.workspace} ${
                hasActiveConversation
                  ? styles.workspaceActive
                  : styles.workspaceChat
              }`}
            >
              <section
                className={`${styles.hero} ${
                  hasActiveConversation ? styles.heroActive : styles.heroChat
                }`}
              >
                <div className={styles.threadScroll}>
                  <div className={styles.threadInner}>
                    {hasActiveConversation && project && (
                      <div className={styles.agentStepsWrap}>
                        {project.plan && (
                          <p className={styles.agentIntro}>
                            I split the request into steps. Below, follow what
                            each agent does.
                          </p>
                        )}
                        <ol className={styles.agentSteps}>
                          {agentSteps.map((step) => (
                            <li
                              key={step.name}
                              className={`${styles.agentStep} ${
                                step.state === "working"
                                  ? styles.agentStepWorking
                                  : ""
                              }`}
                            >
                              <div className={styles.agentStepInfo}>
                                <span className={styles.agentStepName}>
                                  {step.name}
                                </span>
                                <span className={styles.agentStepSub}>
                                  {step.sub}
                                </span>
                              </div>
                              <span
                                className={`${styles.agentStepStatus} ${
                                  step.state === "done"
                                    ? styles.statusDone
                                    : step.state === "working"
                                      ? styles.statusWorking
                                      : step.state === "failed"
                                        ? styles.statusFailed
                                        : styles.statusWaiting
                                }`}
                              >
                                {STEP_STATUS_LABELS[step.state]}
                              </span>
                            </li>
                          ))}
                        </ol>
                      </div>
                    )}

                  {!hasMessages ? (
                    <div className={styles.chatIntro}>
                      <RobotMark size={88} className={styles.chatRobot} />
                      <h1 className={styles.chatTitle}>What app are we building?</h1>
                      <p className={styles.chatSubtitle}>
                        Describe what it does, who uses it and what data it saves.
                      </p>
                    </div>
                  ) : (
                    <div
                      className={styles.messages}
                      role="log"
                      aria-label="Conversation"
                    >
                      {isLoadingMessages ? (
                        <p className={styles.subtitle} role="status">
                          Loading messages…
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

                  {isEditing && (
                    <div
                      className={`${styles.message} ${styles.messageAssistant}`}
                      role="status"
                      aria-live="polite"
                    >
                      <strong className={styles.messageRole}>Assistant</strong>
                      <p className={styles.messageContent}>
                        Applying your edit…
                      </p>
                    </div>
                  )}

                  {error && (
                    <p className={styles.error} role="alert">
                      {error}
                    </p>
                  )}

                  {hasActiveConversation && (
                    <div className={styles.inlineCards}>
                      <div id="plan-card" className={styles.cardAnchor}>
                        <ProjectPlanPanel />
                      </div>
                      {project && (
                        <div id="build-card" className={styles.cardAnchor}>
                          <BuildPanel />
                        </div>
                      )}
                    </div>
                  )}
                    </div>
                  </div>

                {showActionRow && (
                  <div
                    className={styles.actionRow}
                    role="group"
                    aria-label="Conversation sections"
                  >
                    {showPlanAction && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => scrollToCard("plan-card")}
                      >
                        Plan
                      </Button>
                    )}
                    {showBuildAction && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => scrollToCard("build-card")}
                      >
                        Build
                      </Button>
                    )}
                    {showPreviewAction && (
                      <Button
                        variant="ghost"
                        size="sm"
                        className={styles.actionButton}
                        aria-expanded={previewOpen}
                        onClick={() => setPreviewOpen(true)}
                      >
                        Preview
                      </Button>
                    )}
                  </div>
                )}

                <div className={styles.promptPinned}>
                  <div className={styles.promptInner}>
                    <PromptBox
                      onSend={handleSendMessage}
                      busy={isEditing}
                      placeholder={
                        isEditing
                          ? "Applying your edit…"
                          : canEdit
                            ? "Describe an edit, e.g. make the header blue…"
                            : undefined
                      }
                    />
                  </div>
                </div>
              </section>

              {hasActiveConversation && (
                <PreviewPanel
                  open={previewOpen}
                  onClose={() => setPreviewOpen(false)}
                />
              )}
            </div>
          </main>
        )}
      </div>
    </div>
  );
}
