import { useEffect, useRef } from "react";

/**
 * Calls callback on an interval while the tab is visible.
 */
export function usePolling(callback, intervalMs = 15000, enabled = true) {
  const saved = useRef(callback);
  useEffect(() => {
    saved.current = callback;
  }, [callback]);

  useEffect(() => {
    if (!enabled || !intervalMs) return;
    const id = setInterval(() => {
      if (document.visibilityState === "visible") {
        saved.current();
      }
    }, intervalMs);
    return () => clearInterval(id);
  }, [intervalMs, enabled]);
}
