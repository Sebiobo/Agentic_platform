import { apiFetch } from "../../lib/apiClient";

export type ProjectStatus =
  | "planning"
  | "needs_clarification"
  | "ready_for_approval"
  | "approved"
  | "generating"
  | "preview_ready"
  | "failed";

export type PlanPriority = "must_have" | "nice_to_have";

export type PlannedFeature = {
  name: string;
  description: string;
  priority: PlanPriority;
};

export type PlannedPage = {
  name: string;
  purpose: string;
  features: string[];
};

export type ProjectPlan = {
  summary: string;
  target_users: string;
  stack: "react_vite_typescript";
  features: PlannedFeature[];
  pages: PlannedPage[];
  design_direction: string;
  assumptions: string[];
  open_questions: string[];
  acceptance_criteria: string[];
};

export type Project = {
  id: string;
  title: string;
  status: ProjectStatus;
  plan: ProjectPlan | null;
  created_at: string;
  updated_at: string;
};

export class ProjectApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ProjectApiError";
    this.status = status;
  }
}

function errorMessage(status: number, detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg).join(", ");
  }
  return `Request failed (${status})`;
}

async function throwIfError(res: Response): Promise<void> {
  if (res.ok) return;
  const body = await res.json().catch(() => null);
  throw new ProjectApiError(res.status, errorMessage(res.status, body?.detail));
}

export async function createProject(initialPrompt: string): Promise<Project> {
  const res = await apiFetch("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ initial_prompt: initialPrompt }),
  });

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(errorMessage(res.status, body?.detail));
  }
  return res.json();
}

export async function getProject(projectId: string): Promise<Project> {
  const res = await apiFetch(`/api/projects/${projectId}`);
  await throwIfError(res);
  return res.json();
}

export async function generateProjectPlan(projectId: string): Promise<Project> {
  const res = await apiFetch(`/api/projects/${projectId}/plan/generate`, {
    method: "POST",
  });
  await throwIfError(res);
  return res.json();
}

export async function approveProjectPlan(projectId: string): Promise<Project> {
  const res = await apiFetch(`/api/projects/${projectId}/plan/approve`, {
    method: "POST",
  });
  await throwIfError(res);
  return res.json();
}
