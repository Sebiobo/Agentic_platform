import { useRef, useState } from "react";
import { ArrowUpIcon, PaperclipIcon } from "../../../components/ui/icons";
import { useChat } from "../useChat";
import styles from "./PromptBox.module.css";

const SUGGESTIONS = [
  "Create a website",
  "Build a dashboard",
  "Create an AI app",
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
      <div className={styles.box}>
        <textarea
          ref={textareaRef}
          className={styles.textarea}
          placeholder="Describe the app you want to build..."
          aria-label="Describe the app you want to build"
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
          <button type="button" className={styles.attach} disabled>
            <PaperclipIcon />
            Attach
          </button>

          <button
            type="button"
            className={styles.send}
            aria-label="Send message"
            disabled={!value.trim() || isSending}
            onClick={handleSend}
          >
            <ArrowUpIcon />
          </button>
        </div>
      </div>

      <p className={styles.srOnly} role="status">
        {isSending ? "Sending your message…" : ""}
      </p>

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
    </div>
  );
}