import { createContext } from "react";
import type { Build, ProjectPreview } from "./api";

export type BuildContextValue = {
  build: Build | null;
  lastGoodBuild: Build | null;
  isLoadingBuild: boolean;
  isStarting: boolean;
  isStartingEdit: boolean;
  isEditing: boolean;
  canEdit: boolean;
  editError: string | null;
  editInstruction: string | null;
  buildError: string | null;
  canStart: boolean;
  canRetry: boolean;
  startBuild: () => Promise<void>;
  startEdit: (instruction: string) => Promise<void>;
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
