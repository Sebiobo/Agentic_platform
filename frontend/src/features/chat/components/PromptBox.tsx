import { useRef, useState } from "react";
import { ArrowUpIcon } from "../../../components/ui/icons";
import { useChat } from "../useChat";
import styles from "./PromptBox.module.css";

const SUGGESTIONS = [
  "Small online store",
  "Appointments for a salon",
  "Team task list",
];

export default function PromptBox() {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const { sendMessage, isSending, activeConversationId } = useChat();

  function applySuggestion(text: string) {
    setValue(text);
    textareaRef.current?.focus();
  }

  async function handleSend() {
    if (!value.trim() || isSending) return;
    const textToSend = value;
    setValue("");
    await sendMessage(textToSend);
  }

  return (
    <div className={styles.wrapper}>
      {!activeConversationId && (
        <ul className={styles.suggestions}>
          {SUGGESTIONS.map((suggestion) => (
            <li key={suggestion}>
              <button
                type="button"
                className={styles.chip}
                onClick={() => applySuggestion(suggestion)}
              >
                {suggestion}
              </button>
            </li>
          ))}
        </ul>
      )}

      <div className={styles.box}>
        <textarea
          ref={textareaRef}
          className={styles.textarea}
          placeholder="I want an app that..."
          aria-label="App description"
          rows={3}
          value={value}
          disabled={isSending}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              handleSend();
            }
          }}
        />

        <div className={styles.actions}>
          <button
            type="button"
            className={styles.send}
            disabled={!value.trim() || isSending}
            onClick={handleSend}
          >
            <ArrowUpIcon />
            Send
          </button>
        </div>
      </div>

      <p className={styles.srOnly} role="status">
        {isSending ? "Sending message…" : ""}
      </p>
    </div>
  );
}
