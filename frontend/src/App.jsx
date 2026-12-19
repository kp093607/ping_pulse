import { useEffect, useState } from "react";
import { api } from "./api/client";
import MonitorForm from "./components/MonitorForm";
import Navbar from "./components/Navbar";
import { ToastProvider, useToast } from "./components/Toasts";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { useRoute } from "./hooks/useRoute";
import AlertChannels from "./pages/AlertChannels";
import Dashboard from "./pages/Dashboard";
import Incidents from "./pages/Incidents";
import Login from "./pages/Login";
import MonitorDetail from "./pages/MonitorDetail";
import NotFound from "./pages/NotFound";
import Register from "./pages/Register";
import SlaReport from "./pages/SlaReport";
import StatusPage from "./pages/StatusPage";

function getInitialTheme() {
  try {
    const saved = localStorage.getItem("pingpulse_theme");
    if (saved === "dark" || saved === "light") return saved;
  } catch {
    // ignore
  }
  if (typeof window !== "undefined" && window.matchMedia) {
    return window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }
  return "dark";
}

function AppRouter() {
  const { path, navigate } = useRoute();
  const { isAuthenticated, loading } = useAuth();
  const { pushToast } = useToast();

  const [theme, setTheme] = useState(getInitialTheme);
  const [addOpen, setAddOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [refreshSignal, setRefreshSignal] = useState(0);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("pingpulse_theme", theme);
    } catch {
      // ignore
    }
  }, [theme]);

  const toggleTheme = () => setTheme((prev) => (prev === "dark" ? "light" : "dark"));

  const handleCreateMonitor = async (payload) => {
    setCreating(true);
    try {
      const created = await api.post("/monitors/", payload);
      setAddOpen(false);
      setRefreshSignal((s) => s + 1);
      pushToast(`Monitor "${created.name}" created`, "success");
      navigate(`/monitors/${created.id}`);
    } finally {
      setCreating(false);
    }
  };

  // Public status page works with or without authentication
  const statusMatch = path.match(/^\/status\/([^/]+)$/);
  if (statusMatch) {
    return (
      <StatusPage
        username={decodeURIComponent(statusMatch[1])}
        theme={theme}
        onToggleTheme={toggleTheme}
        navigate={navigate}
        isAuthenticated={isAuthenticated}
      />
    );
  }

  if (loading) {
    return (
      <div className="min-vh-100 d-flex align-items-center justify-content-center text-muted-pp">
        Loading PingPulse...
      </div>
    );
  }

  if (path === "/login") {
    if (isAuthenticated) {
      navigate("/dashboard", { replace: true });
      return null;
    }
    return <Login navigate={navigate} />;
  }

  if (path === "/register") {
    if (isAuthenticated) {
      navigate("/dashboard", { replace: true });
      return null;
    }
    return <Register navigate={navigate} />;
  }

  if (!isAuthenticated) {
    return <Login navigate={navigate} />;
  }

  let page;
  const monitorMatch = path.match(/^\/monitors\/(\d+)$/);

  if (path === "/" || path === "/dashboard") {
    page = (
      <Dashboard
        navigate={navigate}
        onAddMonitor={() => setAddOpen(true)}
        refreshSignal={refreshSignal}
      />
    );
  } else if (monitorMatch) {
    page = <MonitorDetail monitorId={monitorMatch[1]} navigate={navigate} />;
  } else if (path === "/incidents") {
    page = <Incidents navigate={navigate} />;
  } else if (path === "/reports") {
    page = <SlaReport navigate={navigate} />;
  } else if (path === "/alerts") {
    page = <AlertChannels />;
  } else {
    page = <NotFound navigate={navigate} />;
  }

  return (
    <div className="app-shell">
      <Navbar
        route={path}
        navigate={navigate}
        theme={theme}
        onToggleTheme={toggleTheme}
        onAddMonitor={() => setAddOpen(true)}
      />
      <main className="app-main">{page}</main>
      <MonitorForm
        open={addOpen}
        onClose={() => setAddOpen(false)}
        onSubmit={handleCreateMonitor}
        submitting={creating}
      />
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <AppRouter />
      </ToastProvider>
    </AuthProvider>
  );
}
