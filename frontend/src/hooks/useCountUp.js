import { useEffect, useRef, useState } from "react";

/**
 * Smoothly animates a numeric stat value using easeOutCubic.
 */
export function useCountUp(target, { duration = 520, decimals = 0 } = {}) {
  const isValid = target !== null && target !== undefined && !Number.isNaN(Number(target));
  const numericTarget = isValid ? Number(target) : 0;
  const [display, setDisplay] = useState(numericTarget);
  const fromRef = useRef(0);

  useEffect(() => {
    if (!isValid) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (prefersReduced) {
      fromRef.current = numericTarget;
      setDisplay(numericTarget);
      return;
    }

    const startVal = fromRef.current;
    const diff = numericTarget - startVal;
    if (Math.abs(diff) < 0.001) {
      setDisplay(numericTarget);
      return;
    }

    let rafId;
    const startTime = performance.now();

    const tick = (now) => {
      const elapsed = now - startTime;
      const t = Math.min(1, elapsed / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      const val = startVal + diff * eased;
      setDisplay(val);
      if (t < 1) {
        rafId = requestAnimationFrame(tick);
      } else {
        fromRef.current = numericTarget;
      }
    };

    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [numericTarget, isValid, duration]);

  if (!isValid) return null;
  return decimals > 0 ? Number(display.toFixed(decimals)) : Math.round(display);
}
