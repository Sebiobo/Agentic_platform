import { apiFetch } from "../../lib/apiClient";
import type { ProjectPlan } from "../projects/api";

export type BuildStatus = "queued" | "running" | "succeeded" | "failed";

export type BuildPhase = "generating" | "building" | "reviewing";

export type Build = {
  id: string;
  project_id: string;
  attempt: number;
  status: BuildStatus;
  phase: BuildPhase | null;
  plan_snapshot: ProjectPlan;
  template_version: string;
  error_code: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
};

export class BuildApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "BuildApiError";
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
  throw new BuildApiError(res.status, errorMessage(res.status, body?.detail));
}

export async function createBuild(projectId: string): Promise<Build> {
  const res = await apiFetch(`/api/projects/${projectId}/builds`, {
    method: "POST",
  });
  await throwIfError(res);
  return res.json();
}

export async function getLatestBuild(
  projectId: string,
): Promise<Build | null> {
  const res = await apiFetch(`/api/projects/${projectId}/builds/latest`);
  // 404 means the project has no build yet, which is not an error.
  if (res.status === 404) return null;
  await throwIfError(res);
  return res.json();
}
