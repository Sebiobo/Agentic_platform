import { apiFetch } from "../../lib/apiClient";
import type { ProjectPlan } from "../projects/api";

export type BuildStatus = "queued" | "running" | "succeeded" | "failed";

export type BuildPhase = "generating" | "building" | "reviewing";

export type BuildKind = "build" | "edit";

export type Build = {
  id: string;
  project_id: string;
  attempt: number;
  kind: BuildKind;
  edit_instruction: string | null;
  parent_build_id: string | null;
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

export async function getLatestGoodBuild(
  projectId: string,
): Promise<Build | null> {
  const res = await apiFetch(
    `/api/projects/${projectId}/builds/latest-succeeded`,
  );
  // 404 means no successful build yet, which is not an error.
  if (res.status === 404) return null;
  await throwIfError(res);
  return res.json();
}

export async function createEdit(
  projectId: string,
  instruction: string,
): Promise<Build> {
  const res = await apiFetch(`/api/projects/${projectId}/edits`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ instruction }),
  });
  await throwIfError(res);
  return res.json();
}

export type PreviewRunState = "running" | "stopped";

export type ProjectPreview = {
  project_id: string;
  state: PreviewRunState;
  url: string | null;
  container_name: string;
  image_tag: string | null;
};

export async function startPreview(
  projectId: string,
): Promise<ProjectPreview> {
  const res = await apiFetch(`/api/projects/${projectId}/preview/start`, {
    method: "POST",
  });
  await throwIfError(res);
  return res.json();
}

export async function getPreview(
  projectId: string,
): Promise<ProjectPreview> {
  const res = await apiFetch(`/api/projects/${projectId}/preview`);
  await throwIfError(res);
  return res.json();
}

export async function stopPreview(
  projectId: string,
): Promise<ProjectPreview> {
  const res = await apiFetch(`/api/projects/${projectId}/preview/stop`, {
    method: "POST",
  });
  await throwIfError(res);
  return res.json();
}
