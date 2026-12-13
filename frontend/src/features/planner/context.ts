import { createContext } from "react";
import type { Project } from "../projects/api";

export type PlannerContextValue = {
  project: Project | null;
  isLoadingProject: boolean;
  isGenerating: boolean;
  isApproving: boolean;
  error: string | null;
  approvalError: string | null;
  canGenerate: boolean;
  canApprove: boolean;
  disabledReason: string | null;
  hasUserMessage: boolean;
  isLoadingMessages: boolean;
  generatePlan: () => Promise<void>;
  approvePlan: () => Promise<void>;
  refreshProject: () => Promise<void>;
};

export const PlannerContext = createContext<PlannerContextValue | undefined>(
  undefined,
);
