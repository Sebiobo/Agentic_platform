import { useCallback, useEffect, useState } from "react";

const START_DELAY_MS = 600;
const TYPE_DELAY_MS = 60;
const LINE_DELAY_MS = 350;

/** Counts from 0 to `total`: one step per character of `text`, then one
    slower step for each thing revealed after it. New text starts from zero;
    reduced motion starts finished. */
export function useTypedSteps(text: string, total: number) {
  const [progress, setProgress] = useState({ text, step: 0 });

  const reducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  ).matches;
  const typedStep = progress.text === text ? progress.step : 0;
  const step = reducedMotion ? total : typedStep;

  useEffect(() => {
    if (step >= total) return;
    let delay = step < text.length ? TYPE_DELAY_MS : LINE_DELAY_MS;
    if (step === 0) delay = START_DELAY_MS;
    const timer = window.setTimeout(
      () => setProgress({ text, step: step + 1 }),
      delay,
    );
    return () => window.clearTimeout(timer);
  }, [text, step, total]);

  const finish = useCallback(
    () => setProgress({ text, step: total }),
    [text, total],
  );

  return { step, finish };
}
