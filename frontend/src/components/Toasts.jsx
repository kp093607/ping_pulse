import { createContext, useCallback, useContext, useState } from "react";
import { AlertTriangleIcon, CheckCircleIcon, CloseIcon } from "./icons";

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const dismiss = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback(
    (message, type = "info", duration = 3800) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev.slice(-3), { id, message, type }]);
      if (duration > 0) {
        setTimeout(() => dismiss(id), duration);
      }
    },
    [dismiss]
  );

  return (
    <ToastContext.Provider value={{ pushToast }}>
      {children}
      <div className="toast-stack no-print" aria-live="polite" aria-atomic="true">
        {toasts.map((t) => (
          <div key={t.id} className={`toast-item ${t.type}`} role="status">
            <span
              className="mt-1 flex-shrink-0"
              style={{
                color:
                  t.type === "success"
                    ? "var(--success)"
                    : t.type === "danger"
                      ? "var(--danger)"
                      : t.type === "warning"
                        ? "var(--warning)"
                        : "var(--accent)",
              }}
            >
              {t.type === "success" ? <CheckCircleIcon size={16} /> : <AlertTriangleIcon size={16} />}
            </span>
            <span className="flex-grow-1">{t.message}</span>
            <button
              type="button"
              className="btn-pp btn-pp-ghost btn-icon"
              style={{ width: 22, height: 22 }}
              onClick={() => dismiss(t.id)}
              aria-label="Dismiss notification"
            >
              <CloseIcon size={13} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used inside ToastProvider");
  return ctx;
}
