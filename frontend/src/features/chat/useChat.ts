import { useContext } from "react";
import { ChatContext } from "./context";

export function useChat() {
  const context = useContext(ChatContext);
  if (!context) {
    throw new Error("useChat trebuie folosit în interiorul unui ChatProvider");
  }
  return context;
}