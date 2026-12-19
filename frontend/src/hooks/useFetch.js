import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api/client";

/**
 * Fetches JSON from the API without flickering on subsequent silent refreshes.
 */
export function useFetch(path, { enabled = true, auth = true } = {}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(Boolean(enabled && path));
  const [refreshing, setRefreshing] = useState(false);
  const hasDataRef = useRef(false);
  const pathRef = useRef(path);

  useEffect(() => {
    if (pathRef.current !== path) {
      hasDataRef.current = false;
      pathRef.current = path;
    }
  }, [path]);

  const execute = useCallback(
    async ({ silent = false } = {}) => {
      if (!enabled || !path) return;
      if (silent && hasDataRef.current) {
        setRefreshing(true);
      } else if (!hasDataRef.current) {
        setLoading(true);
      }
      setError("");
      try {
        const res = await api.get(path, { auth });
        hasDataRef.current = true;
        setData(res);
      } catch (err) {
        if (!silent || !hasDataRef.current) {
          setError(err.message || "Failed to load data.");
        }
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [path, enabled, auth]
  );

  useEffect(() => {
    execute();
  }, [execute]);

  return { data, error, loading, refreshing, refetch: execute, setData };
}
