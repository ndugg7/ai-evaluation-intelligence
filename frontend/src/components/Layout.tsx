import React, { useEffect, useState } from "react";
import { NavLink, Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Bot,
  CheckSquare,
  FileSearch,
  GitCompare,
  Home,
  LayoutDashboard,
  Menu,
  Sliders,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/overview", label: "Executive Overview", icon: LayoutDashboard },
  { to: "/conversations", label: "Conversations & Traces", icon: FileSearch },
  { to: "/workbench", label: "Human Eval Workbench", icon: CheckSquare },
  { to: "/calibration", label: "Scorer Calibration", icon: Sliders },
  { to: "/failures", label: "Failure Intelligence", icon: AlertTriangle },
  { to: "/regressions", label: "Regression & Release", icon: GitCompare },
  { to: "/monitoring", label: "Monitoring & Intake", icon: Activity },
  { to: "/copilot", label: "Evaluation Copilot", icon: Bot },
  { to: "/methodology", label: "Methodology & Evidence", icon: BookOpen },
];

export function Layout({ children }: { children: React.ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="app-shell">
      <div className="mobile-topbar">
        <Link to="/" style={{ color: "#ffffff", fontWeight: 700, fontSize: 15, textDecoration: "none" }}>
          AI Evaluation Intelligence
        </Link>
        <button
          className="mobile-menu-btn"
          onClick={() => setMobileOpen((v) => !v)}
          aria-label="Toggle navigation"
        >
          {mobileOpen ? <X size={16} /> : <Menu size={16} />}
          <span>Menu</span>
        </button>
      </div>

      <div
        className={`sidebar-backdrop ${mobileOpen ? "open" : ""}`}
        onClick={() => setMobileOpen(false)}
      />

      <aside className={`sidebar ${mobileOpen ? "open" : ""}`} aria-label="Main navigation">
        <div className="sidebar-brand" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
          <div>
            <div className="brand-eyebrow">Evaluation Governance</div>
            <Link to="/" style={{ textDecoration: "none" }} onClick={() => setMobileOpen(false)}>
              <div className="brand-title">AI Evaluation Intelligence</div>
            </Link>
            <div className="brand-sub">Analysis Date: 2026-09-15 • Seed 20260915</div>
          </div>
          {mobileOpen && (
            <button
              className="mobile-menu-btn"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation"
              style={{ padding: "4px 6px" }}
            >
              <X size={15} />
            </button>
          )}
        </div>

        <div className="nav-section-label">Platform Modules</div>
        <ul className="nav-list">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
                onClick={() => setMobileOpen(false)}
              >
                <Icon size={16} />
                <span>{label}</span>
              </NavLink>
            </li>
          ))}
        </ul>

        <div className="nav-section-label">Overview</div>
        <ul className="nav-list">
          <li>
            <NavLink to="/" end className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`} onClick={() => setMobileOpen(false)}>
              <Home size={16} />
              <span>Landing Page</span>
            </NavLink>
          </li>
        </ul>

        <div className="sidebar-footer">
          <div style={{ color: "#e2e8f0", fontWeight: 600, marginBottom: 4 }}>Nandlal Duggirala</div>
          <div>Independent portfolio demonstration. Not affiliated with Gusto. All data, agents, and reference labels are synthetic.</div>
        </div>
      </aside>

      <div className="main-area">
        <div className="disclosure-bar">
          <div>
            <strong>Synthetic Demonstration Mode:</strong> Read-only SQLite dataset • Simulated agents • No external LLM • Not affiliated with Gusto.
          </div>
          <div className="disclosure-pill">Analysis Date: 2026-09-15</div>
        </div>
        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
