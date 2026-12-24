import { createContext } from "react";
import type { Build, ProjectPreview } from "./api";

export type BuildContextValue = {
  build: Build | null;
  isLoadingBuild: boolean;
  isStarting: boolean;
  buildError: string | null;
  canStart: boolean;
  canRetry: boolean;
  startBuild: () => Promise<void>;
  preview: ProjectPreview | null;
  isLoadingPreview: boolean;
  isStartingPreview: boolean;
  isStoppingPreview: boolean;
  previewError: string | null;
  canPreview: boolean;
  startPreview: () => Promise<void>;
  stopPreview: () => Promise<void>;
};

export const BuildContext = createContext<BuildContextValue | undefined>(
  undefined,
);
