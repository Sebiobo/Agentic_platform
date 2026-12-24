import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { usePlanner } from "../planner/usePlanner";
import {
  BuildApiError,
  createBuild,
  getLatestBuild,
  getPreview,
  startPreview as startPreviewRequest,
  stopPreview as stopPreviewRequest,
  type Build,
  type ProjectPreview,
} from "./api";
import { BuildContext, type BuildContextValue } from "./context";

const POLL_INTERVAL_MS = 2000;

function isActiveBuild(build: Build | null): boolean {
  return build?.status === "queued" || build?.status === "running";
}

function describeStartError(error: unknown): string {
  if (error instanceof BuildApiError) {
    if (error.status === 401) return "Sign in again to start a build.";
    if (error.status === 404) {
      return "This project could not be found. Refresh the page and try again.";
    }
    if (error.status === 409) {
      const message = error.message.toLowerCase();
      if (message.includes("active build")) {
        return "A build is already in progress for this project.";
      }
      if (message.includes("no plan")) {
        return "This project has no plan to build yet. Approve the plan first, then start the build.";
      }
      return "This project cannot be built right now.";
    }
    return error.message;
  }
  if (error instanceof Error && error.message) return error.message;
  return "The build could not be started. Try again.";
}

function describeLoadError(error: unknown): string {
  if (error instanceof BuildApiError) {
    if (error.status === 401) {
      return "Sign in again to load the build status.";
    }
    return "The build status could not be loaded. Try again.";
  }
  if (error instanceof Error && error.message) return error.message;
  return "The build status could not be loaded. Try again.";
}

function describePreviewLoadError(error: unknown): string {
  if (error instanceof BuildApiError) {
    if (error.status === 401) {
      return "Sign in again to load the preview status.";
    }
    return "The preview status could not be loaded. Try again.";
  }
  if (error instanceof Error && error.message) return error.message;
  return "The preview status could not be loaded. Try again.";
}

function describePreviewStartError(error: unknown): string {
  if (error instanceof BuildApiError) {
    if (error.status === 401) return "Sign in again to start a preview.";
    if (error.status === 404) {
      return "This project could not be found. Refresh the page and try again.";
    }
    if (error.status === 409) {
      return (
        error.message || "Preview is available after a successful build."
      );
    }
    if (error.status === 503) {
      return "Docker is not running on the backend host.";
    }
    return error.message;
  }
  if (error instanceof Error && error.message) return error.message;
  return "The preview could not be started. Try again.";
}

function describePreviewStopError(error: unknown): string {
  if (error instanceof BuildApiError) {
    if (error.status === 401) return "Sign in again to stop the preview.";
    if (error.status === 404) {
      return "This project could not be found. Refresh the page and try again.";
    }
    if (error.status === 503) {
      return "Docker is not running on the backend host.";
    }
    return error.message;
  }
  if (error instanceof Error && error.message) return error.message;
  return "The preview could not be stopped. Try again.";
}

function describePollError(error: unknown): string {
  if (error instanceof BuildApiError && error.status === 401) {
    return "Sign in again to keep watching the build status.";
  }
  return "Couldn't refresh the build status. Showing the last known status.";
}

export function BuildProvider({ children }: { children: ReactNode }) {
  const { project, refreshProject } = usePlanner();
  const projectId = project?.id ?? null;

  const [build, setBuild] = useState<Build | null>(null);
  const [isLoadingBuild, setIsLoadingBuild] = useState(false);
  const [isStarting, setIsStarting] = useState(false);
  const [buildError, setBuildError] = useState<string | null>(null);

  const [preview, setPreview] = useState<ProjectPreview | null>(null);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const [isStartingPreview, setIsStartingPreview] = useState(false);
  const [isStoppingPreview, setIsStoppingPreview] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  const projectIdRef = useRef<string | null>(projectId);
  const loadTokenRef = useRef(0);
  const startTokenRef = useRef(0);
  const startingRef = useRef(false);
  const previewLoadTokenRef = useRef(0);
  const previewActionTokenRef = useRef(0);
  const startingPreviewRef = useRef(false);
  const stoppingPreviewRef = useRef(false);
  const pollInFlightRef = useRef(false);
  const refreshedBuildIdRef = useRef<string | null>(null);

  useEffect(() => {
    projectIdRef.current = projectId;
  }, [projectId]);

  useEffect(() => {
    const token = loadTokenRef.current + 1;
    loadTokenRef.current = token;

    startTokenRef.current += 1;
    startingRef.current = false;
    setIsStarting(false);
    setBuild(null);
    setBuildError(null);
    refreshedBuildIdRef.current = null;

    if (!projectId) {
      setIsLoadingBuild(false);
      return;
    }

    setIsLoadingBuild(true);

    void (async () => {
      try {
        const data = await getLatestBuild(projectId);
        if (loadTokenRef.current !== token) return;
        if (projectIdRef.current !== projectId) return;
        setBuild(data);
      } catch (err) {
        if (loadTokenRef.current !== token) return;
        if (projectIdRef.current !== projectId) return;
        setBuildError(describeLoadError(err));
      } finally {
        if (loadTokenRef.current === token) {
          setIsLoadingBuild(false);
        }
      }
    })();
  }, [projectId]);

  // Preview state is loaded once per project; it changes only via the
  // start/stop actions below (no polling).
  useEffect(() => {
    const token = previewLoadTokenRef.current + 1;
    previewLoadTokenRef.current = token;

    previewActionTokenRef.current += 1;
    startingPreviewRef.current = false;
    stoppingPreviewRef.current = false;
    setIsStartingPreview(false);
    setIsStoppingPreview(false);
    setPreview(null);
    setPreviewError(null);

    if (!projectId) {
      setIsLoadingPreview(false);
      return;
    }

    setIsLoadingPreview(true);

    void (async () => {
      try {
        const data = await getPreview(projectId);
        if (previewLoadTokenRef.current !== token) return;
        if (projectIdRef.current !== projectId) return;
        setPreview(data);
      } catch (err) {
        if (previewLoadTokenRef.current !== token) return;
        if (projectIdRef.current !== projectId) return;
        setPreviewError(describePreviewLoadError(err));
      } finally {
        if (previewLoadTokenRef.current === token) {
          setIsLoadingPreview(false);
        }
      }
    })();
  }, [projectId]);

  const buildId = build?.id ?? null;
  const buildStatus = build?.status ?? null;

  useEffect(() => {
    if (
      !projectId ||
      (buildStatus !== "queued" && buildStatus !== "running")
    ) {
      return;
    }

    const poll = async () => {
      if (pollInFlightRef.current) return;
      pollInFlightRef.current = true;

      try {
        const data = await getLatestBuild(projectId);
        if (projectIdRef.current !== projectId) return;
        // A missing build while polling should not wipe the last known state.
        if (!data) return;

        setBuild(data);
        setBuildError(null);

        if (
          (data.status === "succeeded" || data.status === "failed") &&
          refreshedBuildIdRef.current !== data.id
        ) {
          refreshedBuildIdRef.current = data.id;
          void refreshProject();
        }
      } catch (err) {
        if (projectIdRef.current !== projectId) return;
        setBuildError(describePollError(err));
      } finally {
        pollInFlightRef.current = false;
      }
    };

    const interval = setInterval(() => {
      void poll();
    }, POLL_INTERVAL_MS);

    return () => {
      clearInterval(interval);
      pollInFlightRef.current = false;
    };
  }, [projectId, buildId, buildStatus, refreshProject]);

  const startBuild = useCallback(async () => {
    const pid = projectIdRef.current;
    if (!pid || startingRef.current) return;

    startingRef.current = true;
    const token = startTokenRef.current + 1;
    startTokenRef.current = token;
    setIsStarting(true);
    setBuildError(null);

    try {
      const data = await createBuild(pid);
      if (startTokenRef.current !== token) return;
      if (projectIdRef.current !== pid) return;
      // New attempt must refresh the project again when it terminates.
      refreshedBuildIdRef.current = null;
      setBuild(data);
    } catch (err) {
      if (startTokenRef.current !== token) return;
      if (projectIdRef.current !== pid) return;
      setBuildError(describeStartError(err));
    } finally {
      if (startTokenRef.current === token) {
        startingRef.current = false;
        setIsStarting(false);
      }
    }
  }, []);

  const startPreview = useCallback(async () => {
    const pid = projectIdRef.current;
    if (!pid || startingPreviewRef.current || stoppingPreviewRef.current) {
      return;
    }

    startingPreviewRef.current = true;
    const token = previewActionTokenRef.current + 1;
    previewActionTokenRef.current = token;
    setIsStartingPreview(true);
    setPreviewError(null);

    try {
      const data = await startPreviewRequest(pid);
      if (previewActionTokenRef.current !== token) return;
      if (projectIdRef.current !== pid) return;
      setPreview(data);
    } catch (err) {
      if (previewActionTokenRef.current !== token) return;
      if (projectIdRef.current !== pid) return;
      setPreviewError(describePreviewStartError(err));
    } finally {
      if (previewActionTokenRef.current === token) {
        startingPreviewRef.current = false;
        setIsStartingPreview(false);
      }
    }
  }, []);

  const stopPreview = useCallback(async () => {
    const pid = projectIdRef.current;
    if (!pid || startingPreviewRef.current || stoppingPreviewRef.current) {
      return;
    }

    stoppingPreviewRef.current = true;
    const token = previewActionTokenRef.current + 1;
    previewActionTokenRef.current = token;
    setIsStoppingPreview(true);
    setPreviewError(null);

    try {
      const data = await stopPreviewRequest(pid);
      if (previewActionTokenRef.current !== token) return;
      if (projectIdRef.current !== pid) return;
      setPreview(data);
    } catch (err) {
      if (previewActionTokenRef.current !== token) return;
      if (projectIdRef.current !== pid) return;
      setPreviewError(describePreviewStopError(err));
    } finally {
      if (previewActionTokenRef.current === token) {
        stoppingPreviewRef.current = false;
        setIsStoppingPreview(false);
      }
    }
  }, []);

  const canStart = Boolean(
    project && project.status === "approved" && !isActiveBuild(build) && !isStarting,
  );

  const canRetry = Boolean(
    project &&
      project.status === "failed" &&
      build?.status === "failed" &&
      !isStarting,
  );

  const canPreview = Boolean(
    project &&
      build?.status === "succeeded" &&
      !isStartingPreview &&
      !isStoppingPreview,
  );

  const value = useMemo<BuildContextValue>(
    () => ({
      build,
      isLoadingBuild,
      isStarting,
      buildError,
      canStart,
      canRetry,
      startBuild,
      preview,
      isLoadingPreview,
      isStartingPreview,
      isStoppingPreview,
      previewError,
      canPreview,
      startPreview,
      stopPreview,
    }),
    [
      build,
      isLoadingBuild,
      isStarting,
      buildError,
      canStart,
      canRetry,
      startBuild,
      preview,
      isLoadingPreview,
      isStartingPreview,
      isStoppingPreview,
      previewError,
      canPreview,
      startPreview,
      stopPreview,
    ],
  );

  return (
    <BuildContext.Provider value={value}>{children}</BuildContext.Provider>
  );
}
