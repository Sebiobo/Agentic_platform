import { useState, useCallback, useEffect, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/useAuth";
import { createProject } from "../projects/api";
import { ChatContext, type Conversation, type Message } from "./context";
import * as chatApi from "./api";

interface ChatProviderProps {
  children: ReactNode;
}

export function ChatProvider({ children }: ChatProviderProps) {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);

  const [isLoadingConversations, setIsLoadingConversations] = useState(false);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchConversations = useCallback(async () => {
    if (!user) return;
    setIsLoadingConversations(true);
    try {
      const data = await chatApi.getConversations();
      setConversations(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversations.");
    } finally {
      setIsLoadingConversations(false);
    }
  }, [user]);

  useEffect(() => {
    if (user) {
      fetchConversations();
    } else {
      setConversations([]);
      setActiveConversationId(null);
      setMessages([]);
    }
  }, [user, fetchConversations]);

  const selectConversation = useCallback(async (conversationId: string) => {
    setActiveConversationId(conversationId);
    setIsLoadingMessages(true);
    setError(null);

    try {
      const data = await chatApi.getMessages(conversationId);
      setMessages(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load messages.");
    } finally {
      setIsLoadingMessages(false);
    }
  }, []);

  const startNewChat = useCallback(() => {
    setActiveConversationId(null);
    setMessages([]);
    setError(null);
  }, []);

  const sendMessage = useCallback(
    async (content: string) => {
      const trimmed = content.trim();
      if (!trimmed || isSending) return false;

      if (!user) {
        navigate("/signin");
        return false;
      }

      const tempId = crypto.randomUUID();
      const optimisticMsg: Message = {
        id: tempId,
        role: "user",
        content: trimmed,
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, optimisticMsg]);
      setIsSending(true);
      setError(null);

      try {
        let targetConversationId = activeConversationId;

        if (!targetConversationId) {
          const project = await createProject(trimmed);
          const newConversation = await chatApi.createConversation({
            project_id: project.id,
          });
          targetConversationId = newConversation.id;
          setActiveConversationId(newConversation.id);
          setConversations((prev) => [newConversation, ...prev]);
        }

        const savedMessage = await chatApi.sendMessage(targetConversationId, {
          content: trimmed,
        });

        setMessages((prev) =>
          prev.map((msg) => (msg.id === tempId ? savedMessage : msg))
        );
        return true;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to send message.");
        setMessages((prev) => prev.filter((msg) => msg.id !== tempId));
        return false;
      } finally {
        setIsSending(false);
      }
    },
    [activeConversationId, isSending, user, navigate]
  );

  return (
    <ChatContext.Provider
      value={{
        conversations,
        activeConversationId,
        messages,
        isLoadingConversations,
        isLoadingMessages,
        isSending,
        error,
        fetchConversations,
        selectConversation,
        startNewChat,
        sendMessage,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}