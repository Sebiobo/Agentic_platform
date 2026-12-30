import { useRef, useState } from "react";
import { ArrowUpIcon } from "../../../components/ui/icons";
import TerminalPrompt from "../../../components/ui/TerminalPrompt";
import { useChat } from "../useChat";
import styles from "./PromptBox.module.css";

const SUGGESTIONS = [
  "Small online store",
  "Appointments for a salon",
  "Team task list",
];

type PromptBoxProps = {
  /** Sends the text; the page decides if it is a message or an edit. */
  onSend: (content: string) => Promise<void>;
  placeholder?: string;
  /** Blocks sending (the text stays editable for drafting) while busy. */
  busy?: boolean;
};

/** The terminal's input line. */
export default function PromptBox({
  onSend,
  placeholder = "I want an app that...",
  busy = false,
}: PromptBoxProps) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const { isSending, activeConversationId } = useChat();

  function applySuggestion(text: string) {
    setValue(text);
    textareaRef.current?.focus();
  }

  async function handleSend() {
    if (!value.trim() || isSending || busy) return;
    const textToSend = value;
    setValue("");
    await onSend(textToSend);
  }

  return (
    <div className={styles.wrapper}>
      {!activeConversationId && !isSending && (
        <ul className={styles.suggestions} aria-label="Ideas to start from">
          {SUGGESTIONS.map((suggestion) => (
            <li key={suggestion}>
              <button
                type="button"
                className={styles.suggestion}
                onClick={() => applySuggestion(suggestion)}
              >
                {suggestion}
              </button>
            </li>
          ))}
        </ul>
      )}

      <div className={styles.line}>
        <TerminalPrompt />
        <textarea
          ref={textareaRef}
          className={styles.textarea}
          placeholder={placeholder}
          aria-label="Message"
          rows={1}
          value={value}
          readOnly={isSending}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              handleSend();
            }
          }}
        />
        <button
          type="button"
          className={styles.send}
          aria-label="Send"
          disabled={!value.trim() || isSending || busy}
          onClick={handleSend}
        >
          <ArrowUpIcon />
        </button>
      </div>
    </div>
  );
}
