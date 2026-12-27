import { useRef, useState } from "react";
import { ArrowUpIcon } from "../../../components/ui/icons";
import { useChat } from "../useChat";
import styles from "./PromptBox.module.css";

const SUGGESTIONS = [
  "Small online store",
  "Appointments for a salon",
  "Team task list",
];

type PromptBoxProps = {
  // Page-level send routing (e.g. chat message vs. app edit). Falls back
  // to the plain chat send when omitted.
  onSend?: (content: string) => Promise<void>;
  placeholder?: string;
  // Blocks sending (textarea stays usable for drafting) while busy.
  busy?: boolean;
};

export default function PromptBox({
  onSend,
  placeholder = "I want an app that...",
  busy = false,
}: PromptBoxProps = {}) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const { sendMessage, isSending, activeConversationId } = useChat();

  function applySuggestion(text: string) {
    setValue(text);
    textareaRef.current?.focus();
  }

  async function handleSend() {
    if (!value.trim() || isSending || busy) return;
    const textToSend = value;
    setValue("");
    await (onSend ?? sendMessage)(textToSend);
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
          placeholder={placeholder}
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
            disabled={!value.trim() || isSending || busy}
            onClick={handleSend}
          >
            <ArrowUpIcon />
            Send
          </button>
        </div>
      </div>

      <p className={styles.srOnly} role="status">
        {isSending ? "Sending message…" : busy ? "Applying your edit…" : ""}
      </p>
    </div>
  );
}
