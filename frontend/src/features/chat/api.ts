import { apiFetch } from "../../lib/apiClient";
import type { Conversation, Message } from "./context";

export type CreateConversationData = {
  title?: string | null;
};

export type SendMessageData = {
  content: string;
};

function errorMessage(status: number, detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg).join(", ");
  }
  return `Request failed (${status})`;
}

export async function getConversations(): Promise<Conversation[]> {
  const res = await apiFetch("/api/conversations");

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(errorMessage(res.status, body?.detail));
  }
  return res.json();
}

export async function createConversation(
  data: CreateConversationData = {}
): Promise<Conversation> {
  const res = await apiFetch("/api/conversations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(errorMessage(res.status, body?.detail));
  }
  return res.json();
}

export async function getMessages(conversationId: string): Promise<Message[]> {
  const res = await apiFetch(`/api/conversations/${conversationId}/messages`);

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(errorMessage(res.status, body?.detail));
  }
  return res.json();
}

export async function sendMessage(
  conversationId: string,
  data: SendMessageData
): Promise<Message> {
  const res = await apiFetch(`/api/conversations/${conversationId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(errorMessage(res.status, body?.detail));
  }
  return res.json();
}