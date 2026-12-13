import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useChat } from "../chat/useChat";
import {
  approveProjectPlan,
  generateProjectPlan,
  getProject,
  ProjectApiError,
  type Project,
} from "../projects/api";
import { PlannerContext, type PlannerContextValue } from "./context";

function describeLoadError(error: unknown): string {
  if (error instanceof ProjectApiError) {
    if (error.status === 404) return "This project could not be found.";
    if (error.status === 401) return "Sign in again to load this project.";
    return error.message;
  }
  if (error instanceof Error && error.message) return error.message;
  return "The project could not be loaded. Try again.";
}

function describeGenerationError(error: unknown): string {
  if (error instanceof ProjectApiError) {
    if (error.status === 400) {
      return "The planner needs conversation context first. Send a message in this conversation, then try again.";
    }
    if (error.status === 404) {
      return "This project could not be found. Refresh the page and try again.";
    }
    if (error.status === 409) {
      return "Planning is locked for this project. Plans cannot be generated once a project is approved, generating, or has a preview.";
    }
    if (error.status === 503) {
      return "The planner is not configured on the server. Check the backend configuration, then try again.";
    }
    if (error.status === 504) {
      return "The planner took too long to respond. Try again in a moment.";
    }
    if (error.status === 502) {
      return error.message.toLowerCase().includes("invalid")
        ? "The planner returned an invalid plan. Try again."
        : "The planner provider could not complete the request. Try again in a moment.";
    }
    return error.message;
  }
  if (error instanceof Error && error.message) return error.message;
  return "The plan could not be generated. Try again.";
}

function describeApprovalError(error: unknown): string {
  if (error instanceof ProjectApiError) {
    if (error.status === 401) return "Sign in again to approve this plan.";
    if (error.status === 404) {
      return "This project could not be found. Refresh the page and try again.";
    }
    return error.message;
  }
  if (error instanceof Error && error.message) return error.message;
  return "The plan could not be approved. Try again.";
}

function describeDisabledReason(
  project: Project | null,
  isLoadingProject: boolean,
  isGenerating: boolean,
  isSending: boolean,
  isLoadingMessages: boolean,
  hasUserMessage: boolean,
): string | null {
  if (isGenerating) return "Drafting your plan now.";
  if (isLoadingProject) return "Loading this project's plan…";
  if (!project) return "This conversation is not linked to a project yet.";
  if (isSending) return "Waiting for your message to finish saving…";
  if (isLoadingMessages) return "Checking the conversation for context…";
  if (!hasUserMessage) {
    return "Send a message in this conversation so the planner has context.";
  }
  if (project.status === "approved") {
    return "The plan is locked because this project is already approved.";
  }
  if (project.status === "generating") {
    return "A build is already in progress for this project.";
  }
  if (project.status === "preview_ready") {
    return "This project already has a preview, so the plan is locked.";
  }
  return null;
}

export function PlannerProvider({ children }: { children: ReactNode }) {
  const {
    conversations,
    activeConversationId,
    messages,
    isLoadingMessages,
    isSending,
  } = useChat();

  const activeProjectId =
    conversations.find(
      (conversation) => conversation.id === activeConversationId,
    )?.project_id ?? null;

  const [project, setProject] = useState<Project | null>(null);
  const [isLoadingProject, setIsLoadingProject] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isApproving, setIsApproving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [approvalError, setApprovalError] = useState<string | null>(null);

  const currentProject =
    project && project.id === activeProjectId ? project : null;

  const projectIdRef = useRef<string | null>(activeProjectId);
  const loadRequestRef = useRef(0);
  const generationTokenRef = useRef(0);
  const generatingRef = useRef(false);
  const approvalTokenRef = useRef(0);
  const approvingRef = useRef(false);

  useEffect(() => {
    projectIdRef.current = activeProjectId;
  }, [activeProjectId]);

  useEffect(() => {
    const requestId = loadRequestRef.current + 1;
    loadRequestRef.current = requestId;

    generationTokenRef.current += 1;
    generatingRef.current = false;
    setIsGenerating(false);
    setError(null);

    approvalTokenRef.current += 1;
    approvingRef.current = false;
    setIsApproving(false);
    setApprovalError(null);

    if (!activeProjectId) {
      setProject(null);
      setIsLoadingProject(false);
      return;
    }

    setProject(null);
    setIsLoadingProject(true);

    void (async () => {
      try {
        const data = await getProject(activeProjectId);
        if (loadRequestRef.current !== requestId) return;
        setProject(data);
      } catch (err) {
        if (loadRequestRef.current !== requestId) return;
        setError(describeLoadError(err));
      } finally {
        if (loadRequestRef.current === requestId) {
          setIsLoadingProject(false);
        }
      }
    })();
  }, [activeProjectId]);

  const refreshProject = useCallback(async () => {
    const projectId = projectIdRef.current;
    if (!projectId) return;

    const requestId = loadRequestRef.current + 1;
    loadRequestRef.current = requestId;
    setIsLoadingProject(true);
    setError(null);

    try {
      const data = await getProject(projectId);
      if (loadRequestRef.current !== requestId) return;
      if (projectIdRef.current !== projectId) return;
      setProject(data);
    } catch (err) {
      if (loadRequestRef.current !== requestId) return;
      if (projectIdRef.current !== projectId) return;
      setError(describeLoadError(err));
    } finally {
      if (loadRequestRef.current === requestId) {
        setIsLoadingProject(false);
      }
    }
  }, []);

  const generatePlan = useCallback(async () => {
    const projectId = projectIdRef.current;
    if (!projectId || generatingRef.current) return;

    generatingRef.current = true;
    const token = generationTokenRef.current + 1;
    generationTokenRef.current = token;
    setIsGenerating(true);
    setError(null);

    try {
      const data = await generateProjectPlan(projectId);
      if (generationTokenRef.current !== token) return;
      if (projectIdRef.current !== projectId) return;
      setProject(data);
    } catch (err) {
      if (generationTokenRef.current !== token) return;
      if (projectIdRef.current !== projectId) return;
      setError(describeGenerationError(err));
    } finally {
      if (generationTokenRef.current === token) {
        generatingRef.current = false;
        setIsGenerating(false);
      }
    }
  }, []);

  const approvePlan = useCallback(async () => {
    const projectId = projectIdRef.current;
    if (!projectId || approvingRef.current) return;

    approvingRef.current = true;
    const token = approvalTokenRef.current + 1;
    approvalTokenRef.current = token;
    setIsApproving(true);
    setApprovalError(null);

    try {
      const data = await approveProjectPlan(projectId);
      if (approvalTokenRef.current !== token) return;
      if (projectIdRef.current !== projectId) return;
      setProject(data);
    } catch (err) {
      if (approvalTokenRef.current !== token) return;
      if (projectIdRef.current !== projectId) return;
      setApprovalError(describeApprovalError(err));
    } finally {
      if (approvalTokenRef.current === token) {
        approvingRef.current = false;
        setIsApproving(false);
      }
    }
  }, []);

  const hasUserMessage = useMemo(
    () => messages.some((message) => message.role === "user"),
    [messages],
  );

  const disabledReason = useMemo(
    () =>
      describeDisabledReason(
        currentProject,
        isLoadingProject,
        isGenerating,
        isSending,
        isLoadingMessages,
        hasUserMessage,
      ),
    [
      currentProject,
      isLoadingProject,
      isGenerating,
      isSending,
      isLoadingMessages,
      hasUserMessage,
    ],
  );

  const canGenerate = Boolean(
    currentProject &&
      !isLoadingProject &&
      !isGenerating &&
      disabledReason === null,
  );

  const canApprove = Boolean(
    currentProject &&
      currentProject.plan &&
      currentProject.status === "ready_for_approval" &&
      !isLoadingProject &&
      !isGenerating &&
      !isApproving,
  );

  const value = useMemo<PlannerContextValue>(
    () => ({
      project: currentProject,
      isLoadingProject,
      isGenerating,
      isApproving,
      error,
      approvalError,
      canGenerate,
      canApprove,
      disabledReason,
      hasUserMessage,
      isLoadingMessages,
      generatePlan,
      approvePlan,
      refreshProject,
    }),
    [
      currentProject,
      isLoadingProject,
      isGenerating,
      isApproving,
      error,
      approvalError,
      canGenerate,
      canApprove,
      disabledReason,
      hasUserMessage,
      isLoadingMessages,
      generatePlan,
      approvePlan,
      refreshProject,
    ],
  );

  return (
    <PlannerContext.Provider value={value}>{children}</PlannerContext.Provider>
  );
}
