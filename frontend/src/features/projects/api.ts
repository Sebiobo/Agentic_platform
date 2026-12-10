import { apiFetch } from "../../lib/apiClient";

export type Project = {
  id: string;
  title: string;
  status: string;
  plan: unknown | null;
  created_at: string;
  updated_at: string;
};

function errorMessage(status: number, detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg).join(", ");
  }
  return `Request failed (${status})`;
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
