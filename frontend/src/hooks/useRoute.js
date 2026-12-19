import { useCallback, useEffect, useState } from "react";

function parseHash() {
  const raw = window.location.hash || "#/dashboard";
  const cleaned = raw.startsWith("#") ? raw.slice(1) : raw;
  const pathOnly = cleaned.split("?")[0] || "/dashboard";
  return pathOnly.startsWith("/") ? pathOnly : `/${pathOnly}`;
}

export function useRoute() {
  const [path, setPath] = useState(parseHash);

  useEffect(() => {
    const onHashChange = () => setPath(parseHash());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  const navigate = useCallback((to, { replace = false } = {}) => {
    const target = to.startsWith("#") ? to : `#${to.startsWith("/") ? to : `/${to}`}`;
    if (replace) {
      window.history.replaceState(null, "", target);
      setPath(parseHash());
    } else {
      window.location.hash = target;
    }
    window.scrollTo({ top: 0, behavior: "instant" });
  }, []);

  return { path, navigate };
}
