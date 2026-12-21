import { createContext } from "react";
import type { Build } from "./api";

export type BuildContextValue = {
  build: Build | null;
  isLoadingBuild: boolean;
  isStarting: boolean;
  buildError: string | null;
  canStart: boolean;
  canRetry: boolean;
  startBuild: () => Promise<void>;
};

export const BuildContext = createContext<BuildContextValue | undefined>(
  undefined,
);
