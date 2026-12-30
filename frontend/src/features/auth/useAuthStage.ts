import { useOutletContext } from "react-router-dom";
import type { TerminalStatus } from "../../components/ui/TerminalIntro";

export type AuthStageContext = {
  /** Shows a live line in the terminal, only while the caller's page is open. */
  report: (tone: TerminalStatus["tone"], text: string) => void;
};

export function useAuthStage(): AuthStageContext {
  return useOutletContext<AuthStageContext>();
}
