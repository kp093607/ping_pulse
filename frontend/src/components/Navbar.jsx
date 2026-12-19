import { useEffect, useRef, useState } from "react";
import { useAuth } from "../context/AuthContext";
import {
  CloseIcon,
  LogOutIcon,
  MenuIcon,
  MoonIcon,
  PlusIcon,
  PulseLogoIcon,
  SunIcon,
  UserIcon,
} from "./icons";

export default function Navbar({ route, navigate, theme, onToggleTheme, onAddMonitor }) {
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    const onClickOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  const navItems = [
    { label: "Dashboard", path: "/dashboard" },
    { label: "Incidents", path: "/incidents" },
    { label: "Reports", path: "/reports" },
    { label: "Alerts", path: "/alerts" },
    { label: "Status Page", path: `/status/${user?.username || "demo"}` },
  ];

  const isActive = (itemPath) => {
    if (itemPath === "/dashboard") {
      return route === "/dashboard" || route === "/" || route.startsWith("/monitors/");
    }
    return route.startsWith(itemPath);
  };

  const handleNav = (to) => {
    setMobileOpen(false);
    navigate(to);
  };

  const handleLogout = async () => {
    setMenuOpen(false);
    await logout();
    navigate("/login");
  };

  return (
    <header className="pp-navbar">
      <div className="container-pp pp-navbar-inner">
        <div className="d-flex align-items-center gap-4">
          <a
            href="#/dashboard"
            className="pp-brand"
            onClick={(e) => {
              e.preventDefault();
              handleNav("/dashboard");
            }}
          >
            <span className="pp-brand-mark">
              <PulseLogoIcon size={17} />
            </span>
            <span>PingPulse</span>
          </a>

          <nav className="pp-nav-links d-none d-lg-flex" aria-label="Main navigation">
            {navItems.map((item) => (
              <a
                key={item.path}
                href={`#${item.path}`}
                className={`pp-nav-link ${isActive(item.path) ? "active" : ""}`}
                onClick={(e) => {
                  e.preventDefault();
                  handleNav(item.path);
                }}
              >
                {item.label}
              </a>
            ))}
          </nav>
        </div>

        <div className="pp-nav-actions">
          <button
            type="button"
            className="btn-pp btn-pp-ghost btn-icon"
            onClick={onToggleTheme}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
            title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
          >
            {theme === "dark" ? <SunIcon size={16} /> : <MoonIcon size={16} />}
          </button>

          <button
            type="button"
            className="btn-pp btn-pp-primary btn-pp-sm d-none d-sm-inline-flex"
            onClick={onAddMonitor}
          >
            <PlusIcon size={15} />
            <span>Add monitor</span>
          </button>

          <div className="pp-dropdown d-none d-sm-block" ref={menuRef}>
            <button
              type="button"
              className="btn-pp btn-pp-secondary btn-icon"
              onClick={() => setMenuOpen((o) => !o)}
              aria-label="Account menu"
              aria-expanded={menuOpen}
            >
              <UserIcon size={15} />
            </button>

            {menuOpen && (
              <div className="pp-dropdown-menu pp-modal">
                <div className="pp-dropdown-header">
                  <div className="fw-medium" style={{ fontSize: "0.875rem" }}>
                    {user?.username}
                  </div>
                  <div className="text-muted-pp" style={{ fontSize: "0.75rem" }}>
                    {user?.email}
                  </div>
                </div>
                <button type="button" className="pp-dropdown-item" onClick={() => { setMenuOpen(false); handleNav(`/status/${user?.username}`); }}>
                  <span>Public status page</span>
                </button>
                <button type="button" className="pp-dropdown-item" onClick={() => { setMenuOpen(false); handleNav("/alerts"); }}>
                  <span>Alert settings</span>
                </button>
                <button
                  type="button"
                  className="pp-dropdown-item"
                  style={{ color: "var(--danger)" }}
                  onClick={handleLogout}
                >
                  <LogOutIcon size={14} />
                  <span>Sign out</span>
                </button>
              </div>
            )}
          </div>

          <button
            type="button"
            className="btn-pp btn-pp-secondary btn-icon d-lg-none"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <CloseIcon size={16} /> : <MenuIcon size={16} />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="pp-mobile-menu d-lg-none page-enter">
          <div className="d-flex flex-column gap-1">
            {navItems.map((item) => (
              <a
                key={item.path}
                href={`#${item.path}`}
                className={`pp-nav-link ${isActive(item.path) ? "active" : ""}`}
                onClick={(e) => {
                  e.preventDefault();
                  handleNav(item.path);
                }}
              >
                {item.label}
              </a>
            ))}
            <button
              type="button"
              className="btn-pp btn-pp-primary w-100 mt-2 d-sm-none"
              onClick={() => {
                setMobileOpen(false);
                onAddMonitor();
              }}
            >
              <PlusIcon size={15} />
              <span>Add monitor</span>
            </button>
            <button
              type="button"
              className="btn-pp btn-pp-danger w-100 mt-2 d-sm-none"
              onClick={handleLogout}
            >
              <LogOutIcon size={14} />
              <span>Sign out ({user?.username})</span>
            </button>
          </div>
        </div>
      )}
    </header>
  );
}
